/* SPDX-License-Identifier: Apache-2.0 */
#include <errno.h>
#include <fcntl.h>
#include <inttypes.h>
#include <stdio.h>
#include <sys/ioctl.h>
#include <sys/mman.h>
#include <unistd.h>

#include "driver/i2c_master.h"
#include "esp_rom_crc.h"
#include "esp_video_device.h"
#include "esp_video_init.h"
#include "esp_video_isp_ioctl.h"
#include "freertos/FreeRTOS.h"
#include "freertos/task.h"
#include "linux/videodev2.h"
#include "mbedtls/sha256.h"

#define CHECK(call) do {                                                  \
    printf("TAB5_ISP begin %s\n", #call);                                  \
    errno = 0;                                                           \
    int result = (call);                                                 \
    printf("TAB5_ISP end %s rc=%#x errno=%d\n", #call, result, errno);       \
    ESP_ERROR_CHECK(result == 0 ? ESP_OK : ESP_FAIL);                      \
} while (0)

static esp_err_t write_ioe(i2c_master_dev_handle_t ioe, uint8_t reg, uint8_t value)
{
    const uint8_t bytes[] = {reg, value};
    return i2c_master_transmit(ioe, bytes, sizeof(bytes), 100);
}

/* Use a fixed curve through the public ISP controls for a byte-exact
 * oracle. Stock firmware configures the same ISP entry points via IPA. */
static void configure_isp(int fd)
{
    esp_video_isp_gamma_t gamma = {.enable = true};
    for (unsigned i = 0; i < ISP_GAMMA_CURVE_POINTS_NUM; ++i) {
        unsigned x = (i + 1) * 16;
        gamma.points[i].x = x < 256 ? x : 255;
        gamma.points[i].y = x / 2;
    }
    esp_video_isp_awb_t awb = {.enable = true, .green_max = 100, .rg_max = 3.9f, .bg_max = 3.9f};
    esp_video_isp_af_t af = {
        .enable = true, .edge_thresh = 1,
        .windows = {
            {.top_left = {.x = 288, .y = 88}, .btm_right = {.x = 1311, .y = 1111}}, /* Centered 1024x1024 */
            {.top_left = {.x = 0, .y = 0}, .btm_right = {.x = 799, .y = 599}},
            {.top_left = {.x = 800, .y = 600}, .btm_right = {.x = 1599, .y = 1199}},
        },
    };
    struct v4l2_ext_control controls[] = {
        {.id = V4L2_CID_USER_ESP_ISP_GAMMA, .size = sizeof(gamma), .ptr = &gamma},
        {.id = V4L2_CID_USER_ESP_ISP_AWB, .size = sizeof(awb), .ptr = &awb},
        {.id = V4L2_CID_USER_ESP_ISP_AF, .size = sizeof(af), .ptr = &af},
    };
    for (unsigned i = 0; i < sizeof(controls) / sizeof(controls[0]); ++i) {
        struct v4l2_ext_controls arguments = {
            .ctrl_class = V4L2_CTRL_CLASS_USER, .count = 1, .controls = &controls[i],
        };
        printf("TAB5_ISP control %#lx\n", (unsigned long)controls[i].id);
        CHECK(ioctl(fd, VIDIOC_S_EXT_CTRLS, &arguments));
    }
}

static void queue_buffer(int fd, struct v4l2_buffer *buffer, void **mapping)
{
    CHECK(ioctl(fd, VIDIOC_QUERYBUF, buffer));
    printf("TAB5_ISP begin mmap index=%" PRIu32 "\n", buffer->index);
    *mapping = mmap(NULL, buffer->length, PROT_READ | PROT_WRITE, MAP_SHARED, fd, buffer->m.offset);
    bool valid = *mapping && *mapping != MAP_FAILED;
    printf("TAB5_ISP end mmap index=%" PRIu32 " valid=%d errno=%d\n", buffer->index, valid, errno);
    ESP_ERROR_CHECK(valid ? ESP_OK : ESP_ERR_NO_MEM);
    CHECK(ioctl(fd, VIDIOC_QBUF, buffer));
}

void app_main(void)
{
    const i2c_master_bus_config_t bus_config = {
        .i2c_port = I2C_NUM_1, .sda_io_num = GPIO_NUM_31, .scl_io_num = GPIO_NUM_32,
        .clk_source = I2C_CLK_SRC_DEFAULT, .glitch_ignore_cnt = 7,
        .flags.enable_internal_pullup = true,
    };
    i2c_master_bus_handle_t bus;
    CHECK(i2c_new_master_bus(&bus_config, &bus));
    const i2c_device_config_t ioe_config = {
        .dev_addr_length = I2C_ADDR_BIT_LEN_7, .device_address = 0x43, .scl_speed_hz = 400000,
    };
    i2c_master_dev_handle_t ioe;
    CHECK(i2c_master_bus_add_device(bus, &ioe_config, &ioe));

    /* Tab5 PI4IOE P6 releases CAM_RST before esp_video probes the SCCB ID. */
    CHECK(write_ioe(ioe, 0x07, 0xbf));
    CHECK(write_ioe(ioe, 0x05, 0x40));
    CHECK(write_ioe(ioe, 0x03, 0x40));
    vTaskDelay(pdMS_TO_TICKS(50));

    const esp_video_init_csi_config_t csi = {
        .sccb_config = {.init_sccb = false, .i2c_handle = bus, .freq = 400000},
        .reset_pin = GPIO_NUM_NC, .pwdn_pin = GPIO_NUM_NC,
    };
    const esp_video_init_config_t config = {.csi = &csi};
    CHECK(esp_video_init(&config));

    puts("TAB5_ISP begin open(/dev/video0)");
    const int fd = open(ESP_VIDEO_MIPI_CSI_DEVICE_NAME, O_RDONLY);
    printf("TAB5_ISP end open(/dev/video0) fd=%d errno=%d\n", fd, errno);
    ESP_ERROR_CHECK(fd >= 0 ? ESP_OK : ESP_FAIL);

    puts("TAB5_ISP begin open(/dev/video20)");
    const int meta_fd = open("/dev/video20", O_RDWR);
    printf("TAB5_ISP end open(/dev/video20) fd=%d errno=%d\n", meta_fd, errno);
    ESP_ERROR_CHECK(meta_fd >= 0 ? ESP_OK : ESP_FAIL);
    configure_isp(meta_fd);
    const int meta_type = V4L2_BUF_TYPE_META_CAPTURE;
    struct v4l2_requestbuffers meta_request = {.count = 2, .type = meta_type, .memory = V4L2_MEMORY_MMAP};
    CHECK(ioctl(meta_fd, VIDIOC_REQBUFS, &meta_request));
    ESP_ERROR_CHECK(meta_request.count == 2 ? ESP_OK : ESP_FAIL);
    void *stats[2];
    size_t stats_sizes[2];
    for (unsigned i = 0; i < 2; ++i) {
        struct v4l2_buffer buffer = {.type = meta_type, .memory = meta_request.memory, .index = i};
        queue_buffer(meta_fd, &buffer, &stats[i]);
        stats_sizes[i] = buffer.length;
    }
    CHECK(ioctl(meta_fd, VIDIOC_STREAMON, &meta_type));

    const int type = V4L2_BUF_TYPE_VIDEO_CAPTURE;
    struct v4l2_format format = {.type = type};
    CHECK(ioctl(fd, VIDIOC_G_FMT, &format));
    printf("TAB5_ISP format %" PRIu32 "x%" PRIu32 " fourcc=%08" PRIx32 "\n",
           format.fmt.pix.width, format.fmt.pix.height, format.fmt.pix.pixelformat);
    if (format.fmt.pix.pixelformat != V4L2_PIX_FMT_RGB565) {
        struct v4l2_format requested = {
            .type = type,
            .fmt.pix = {.width = format.fmt.pix.width, .height = format.fmt.pix.height,
                        .pixelformat = V4L2_PIX_FMT_RGB565},
        };
        CHECK(ioctl(fd, VIDIOC_S_FMT, &requested));
        CHECK(ioctl(fd, VIDIOC_G_FMT, &format));
    }
    ESP_ERROR_CHECK(format.fmt.pix.width == 1600 && format.fmt.pix.height == 1200 &&
                    format.fmt.pix.pixelformat == V4L2_PIX_FMT_RGB565 ? ESP_OK : ESP_FAIL);

    struct v4l2_requestbuffers request = {.count = 2, .type = type, .memory = V4L2_MEMORY_MMAP};
    CHECK(ioctl(fd, VIDIOC_REQBUFS, &request));
    ESP_ERROR_CHECK(request.count == 2 ? ESP_OK : ESP_FAIL);
    void *frames[2];
    size_t sizes[2];
    for (unsigned index = 0; index < 2; ++index) {
        struct v4l2_buffer buffer = {.type = type, .memory = request.memory, .index = index};
        queue_buffer(fd, &buffer, &frames[index]);
        sizes[index] = buffer.length;
    }
    CHECK(ioctl(fd, VIDIOC_STREAMON, &type));

    for (unsigned index = 1; index <= 3; ++index) {
        struct v4l2_buffer buffer = {.type = type, .memory = request.memory};
        CHECK(ioctl(fd, VIDIOC_DQBUF, &buffer));
        ESP_ERROR_CHECK(buffer.index < 2 && buffer.bytesused == 1600 * 1200 * 2 &&
                        buffer.bytesused <= sizes[buffer.index] ? ESP_OK : ESP_ERR_INVALID_SIZE);
        const void *bytes = frames[buffer.index];
        uint8_t digest[32];
        ESP_ERROR_CHECK(mbedtls_sha256(bytes, buffer.bytesused, digest, 0));
        printf("TAB5_ISP_FRAME %u bytes=%" PRIu32 " crc32=%08" PRIx32 " sha256=", index,
               buffer.bytesused, esp_rom_crc32_le(0, bytes, buffer.bytesused));
        for (unsigned byte = 0; byte < sizeof(digest); ++byte) {
            printf("%02x", digest[byte]);
        }
        putchar('\n');
        CHECK(ioctl(fd, VIDIOC_QBUF, &buffer));
    }

    /* Two metadata buffers require the driver's continuous AWB ISR to re-arm. */
    for (unsigned index = 0; index < meta_request.count; ++index) {
        struct v4l2_buffer metadata = {.type = meta_type, .memory = meta_request.memory};
        CHECK(ioctl(meta_fd, VIDIOC_DQBUF, &metadata));
        ESP_ERROR_CHECK(metadata.index < 2 && metadata.bytesused == sizeof(esp_video_isp_stats_t)
                        ? ESP_OK : ESP_ERR_INVALID_SIZE);
        const esp_video_isp_stats_t *data = stats[metadata.index];
        printf("TAB5_ISP_STATS flags=%02" PRIx32 " ae=%d awb=%" PRIu32 ",%" PRIu32 ",%" PRIu32 ",%" PRIu32
               " af=%d,%d hist=", data->flags, data->ae.ae_result.luminance[2][2],
               data->awb.awb_result.white_patch_num, data->awb.awb_result.sum_r,
               data->awb.awb_result.sum_g, data->awb.awb_result.sum_b,
               data->af.af_result.definition[0], data->af.af_result.luminance[0]);
        for (unsigned i = 0; i < ISP_HIST_SEGMENT_NUMS; ++i) {
            printf("%s%" PRIu32, i ? "," : "", data->hist.hist_result.hist_value[i]);
        }
        putchar('\n');
    }
    CHECK(ioctl(fd, VIDIOC_STREAMOFF, &type));
    CHECK(ioctl(meta_fd, VIDIOC_STREAMOFF, &meta_type));
    for (unsigned i = 0; i < 2; ++i) {
        CHECK(munmap(stats[i], stats_sizes[i]));
    }
    CHECK(close(meta_fd));
    for (unsigned index = 0; index < 2; ++index) {
        CHECK(munmap(frames[index], sizes[index]));
    }
    CHECK(close(fd));
    CHECK(esp_video_deinit());
    puts("TAB5_ISP_DONE");
}
