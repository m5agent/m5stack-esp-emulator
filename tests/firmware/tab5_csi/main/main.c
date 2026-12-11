/* SPDX-License-Identifier: Apache-2.0 */
#include <inttypes.h>
#include <stdio.h>

#include "driver/i2c_master.h"
#include "esp_cam_ctlr.h"
#include "esp_cam_ctlr_csi.h"
#include "esp_cam_sensor.h"
#include "esp_heap_caps.h"
#include "esp_rom_crc.h"
#include "esp_sccb_i2c.h"
#include "freertos/FreeRTOS.h"
#include "freertos/queue.h"
#include "freertos/task.h"
#include "mbedtls/sha256.h"
#include "sc202cs.h"

#ifdef TAB5_CSI_ZERO_BLOCK_TS
#include <string.h>
#include "hal/dw_gdma_ll.h"
#endif

enum { WIDTH = 1280, HEIGHT = 720, FRAME_SIZE = WIDTH * HEIGHT, FRAME_COUNT = 3 };

#ifdef TAB5_CSI_SHA_IRQ
void check_sha_dma_irq(void);
#endif

#ifdef TAB5_CSI_ZERO_BLOCK_TS
/* Change just the first channel programming, while the sensor is still stopped.
 * The original driver's ISR re-arms subsequent frames with its normal size. */
static void zero_first_block_ts(void)
{
    dw_gdma_dev_t *dma = DW_GDMA_LL_GET_HW(0);
    for (unsigned channel = 0; channel < DW_GDMA_LL_CHANNELS_PER_GROUP; ++channel) {
        const dmac_chn_cfg1_reg_t cfg = {.val = dma->ch[channel].cfg1.val};
        if (!(dma->chen0.val & BIT(channel)) || cfg.tt_fc != DW_GDMA_LL_FLOW_P2M_SRC ||
            cfg.hs_sel_src || cfg.src_per != DW_GDMA_LL_HW_HANDSHAKE_PERIPH_CSI) {
            continue;
        }
        const uint32_t normal = dma->ch[channel].block_ts0.block_ts;
        ESP_ERROR_CHECK(normal == FRAME_SIZE / 8 - 1 ? ESP_OK : ESP_ERR_INVALID_SIZE);
        dw_gdma_ll_channel_enable(dma, channel, false);
        dw_gdma_ll_channel_set_trans_block_size(dma, channel, 1);
        ESP_ERROR_CHECK(dma->ch[channel].block_ts0.block_ts == 0 ? ESP_OK : ESP_ERR_INVALID_RESPONSE);
        dw_gdma_ll_channel_enable(dma, channel, true);
        printf("TAB5_CSI_BLOCK_TS tt_fc=4 original=%" PRIu32 " programmed=0\n", normal);
        return;
    }
    ESP_ERROR_CHECK(ESP_ERR_NOT_FOUND);
}
#endif

static void *buffers[FRAME_COUNT + 1];
static unsigned current_buffer;
static QueueHandle_t frames;

static bool next_buffer(esp_cam_ctlr_handle_t camera, esp_cam_ctlr_trans_t *trans, void *arg)
{
    (void)camera;
    (void)arg;
    trans->buffer = buffers[current_buffer];
    trans->buflen = FRAME_SIZE;
    if (current_buffer < FRAME_COUNT) {
        ++current_buffer;
    }
    return false;
}

static bool frame_done(esp_cam_ctlr_handle_t camera, esp_cam_ctlr_trans_t *trans, void *arg)
{
    (void)camera;
    (void)arg;
    BaseType_t wake = pdFALSE;
    if (trans->buffer != buffers[FRAME_COUNT]) {
        xQueueSendFromISR(frames, trans, &wake);
    }
    return wake == pdTRUE;
}

static void write_ioe(i2c_master_dev_handle_t ioe, uint8_t reg, uint8_t value)
{
    const uint8_t bytes[] = {reg, value};
    ESP_ERROR_CHECK(i2c_master_transmit(ioe, bytes, sizeof(bytes), 100));
}

static void sha256_hex(const void *bytes, size_t size, char hex[65])
{
    uint8_t digest[32];
    ESP_ERROR_CHECK(mbedtls_sha256(bytes, size, digest, 0));
    for (unsigned i = 0; i < sizeof(digest); ++i) {
        snprintf(hex + i * 2, 3, "%02x", digest[i]);
    }
}

static void print_frame(unsigned index, const esp_cam_ctlr_trans_t *trans)
{
    const uint8_t *bytes = trans->buffer;
    char hex[65];
    sha256_hex(bytes, trans->received_size, hex);
    printf("TAB5_CSI_FRAME %u bytes=%zu crc32=%08" PRIx32 " sha256=%s\n",
           index + 1, trans->received_size, esp_rom_crc32_le(0, bytes, trans->received_size), hex);
}

#if CONFIG_MBEDTLS_HARDWARE_SHA
static void check_sha_psram_lengths(uint8_t *bytes)
{
    const size_t lengths[] = {0, 1, 63, 64, 65, 4097};
    for (size_t i = 0; i < lengths[5]; ++i) {
        bytes[i] = (uint8_t)(i * 29 + 7);
    }
    for (size_t i = 0; i < sizeof(lengths) / sizeof(lengths[0]); ++i) {
        char hex[65];
        sha256_hex(bytes, lengths[i], hex);
        printf("TAB5_CSI_SHA_PSRAM bytes=%zu sha256=%s\n", lengths[i], hex);
    }
}
#endif

void app_main(void)
{
    const i2c_master_bus_config_t bus_config = {
        .i2c_port = I2C_NUM_1, .sda_io_num = GPIO_NUM_31, .scl_io_num = GPIO_NUM_32,
        .clk_source = I2C_CLK_SRC_DEFAULT, .glitch_ignore_cnt = 7,
        .flags.enable_internal_pullup = true,
    };
    i2c_master_bus_handle_t bus;
    ESP_ERROR_CHECK(i2c_new_master_bus(&bus_config, &bus));
    const i2c_device_config_t ioe_config = {
        .dev_addr_length = I2C_ADDR_BIT_LEN_7, .device_address = 0x43, .scl_speed_hz = 400000,
    };
    i2c_master_dev_handle_t ioe;
    ESP_ERROR_CHECK(i2c_master_bus_add_device(bus, &ioe_config, &ioe));
    const esp_err_t held_reset = i2c_master_probe(bus, SC202CS_SCCB_ADDR, 100);
    ESP_ERROR_CHECK(held_reset == ESP_ERR_NOT_FOUND ? ESP_OK : ESP_FAIL);
    puts("TAB5_CSI_SCCB_RESET_NACK");

    /* PI4IOE 0x43 P6 is CAM_RST. Configure only that pin in this fixture. */
    write_ioe(ioe, 0x07, 0xbf);
    write_ioe(ioe, 0x05, 0x40);
    write_ioe(ioe, 0x03, 0x40);
    vTaskDelay(pdMS_TO_TICKS(50));

    const sccb_i2c_config_t sccb_config = {
        .dev_addr_length = I2C_ADDR_BIT_LEN_7, .device_address = SC202CS_SCCB_ADDR, .scl_speed_hz = 400000,
    };
    esp_sccb_io_handle_t sccb;
    ESP_ERROR_CHECK(sccb_new_i2c_io(bus, &sccb_config, &sccb));
    esp_cam_sensor_config_t sensor_config = {
        .sccb_handle = sccb, .xclk_pin = GPIO_NUM_NC, .reset_pin = GPIO_NUM_NC,
        .pwdn_pin = GPIO_NUM_NC, .sensor_port = ESP_CAM_SENSOR_MIPI_CSI,
    };
    esp_cam_sensor_device_t *sensor = sc202cs_detect(&sensor_config);
    ESP_ERROR_CHECK(sensor && sensor->id.pid == SC202CS_PID ? ESP_OK : ESP_FAIL);
    printf("TAB5_CSI_SCCB_ID=0x%04x\n", (unsigned)sensor->id.pid);
    ESP_ERROR_CHECK(esp_cam_sensor_set_format(sensor, NULL));
    esp_cam_sensor_format_t mode;
    ESP_ERROR_CHECK(esp_cam_sensor_get_format(sensor, &mode));
    ESP_ERROR_CHECK(mode.width == WIDTH && mode.height == HEIGHT &&
                    mode.format == ESP_CAM_SENSOR_PIXFORMAT_RAW8 ? ESP_OK : ESP_FAIL);

    const esp_cam_ctlr_csi_config_t camera_config = {
        .ctlr_id = 0, .h_res = WIDTH, .v_res = HEIGHT,
        .lane_bit_rate_mbps = mode.mipi_info.mipi_clk / 1000000,
        .input_data_color_type = CAM_CTLR_COLOR_RAW8, .output_data_color_type = CAM_CTLR_COLOR_RAW8,
        .data_lane_num = mode.mipi_info.lane_num, .queue_items = FRAME_COUNT, .bk_buffer_dis = true,
    };
    esp_cam_ctlr_handle_t camera;
    ESP_ERROR_CHECK(esp_cam_new_csi_ctlr(&camera_config, &camera));
    for (unsigned i = 0; i < FRAME_COUNT + 1; ++i) {
        buffers[i] = esp_cam_ctlr_alloc_buffer(camera, FRAME_SIZE, MALLOC_CAP_SPIRAM | MALLOC_CAP_DMA);
        ESP_ERROR_CHECK(buffers[i] ? ESP_OK : ESP_ERR_NO_MEM);
#ifdef TAB5_CSI_ZERO_BLOCK_TS
        memset(buffers[i], 0xa5, FRAME_SIZE);
#endif
    }
    frames = xQueueCreate(FRAME_COUNT, sizeof(esp_cam_ctlr_trans_t));
    ESP_ERROR_CHECK(frames ? ESP_OK : ESP_ERR_NO_MEM);
    const esp_cam_ctlr_evt_cbs_t callbacks = {
        .on_get_new_trans = next_buffer, .on_trans_finished = frame_done,
    };
    ESP_ERROR_CHECK(esp_cam_ctlr_register_event_callbacks(camera, &callbacks, NULL));
    ESP_ERROR_CHECK(esp_cam_ctlr_enable(camera));
    ESP_ERROR_CHECK(esp_cam_ctlr_start(camera));
#ifdef TAB5_CSI_ZERO_BLOCK_TS
    zero_first_block_ts();
#endif
    int stream = 1;
    ESP_ERROR_CHECK(esp_cam_sensor_ioctl(sensor, ESP_CAM_SENSOR_IOC_S_STREAM, &stream));

    esp_cam_ctlr_trans_t received[FRAME_COUNT];
    for (unsigned i = 0; i < FRAME_COUNT; ++i) {
        ESP_ERROR_CHECK(xQueueReceive(frames, &received[i], pdMS_TO_TICKS(2000)) ? ESP_OK : ESP_ERR_TIMEOUT);
        ESP_ERROR_CHECK(received[i].buffer == buffers[i] && received[i].received_size == FRAME_SIZE ?
                        ESP_OK : ESP_ERR_INVALID_SIZE);
    }

    stream = 0;
    ESP_ERROR_CHECK(esp_cam_sensor_ioctl(sensor, ESP_CAM_SENSOR_IOC_S_STREAM, &stream));
    ESP_ERROR_CHECK(esp_cam_ctlr_stop(camera));
    ESP_ERROR_CHECK(esp_cam_ctlr_disable(camera));
    for (unsigned i = 0; i < FRAME_COUNT; ++i) {
        print_frame(i, &received[i]);
    }
#if CONFIG_MBEDTLS_HARDWARE_SHA
    check_sha_psram_lengths(buffers[FRAME_COUNT]);
#endif
#ifdef TAB5_CSI_SHA_IRQ
    check_sha_dma_irq();
#endif
    puts("TAB5_CSI_DONE");
}
