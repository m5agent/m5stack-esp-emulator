// SPDX-License-Identifier: Apache-2.0
#include <inttypes.h>
#include <stdatomic.h>
#include <stdbool.h>
#include <stdint.h>
#include <stdio.h>
#include <string.h>

#include "driver/gpio.h"
#include "esp_timer.h"
#include "esp_rom_sys.h"
#include "esp_private/periph_ctrl.h"
#include "modem/modem_lpcon_reg.h"
#include "soc/soc.h"
#include "freertos/FreeRTOS.h"
#include "freertos/task.h"
#include "host/ble_gatt.h"
#include "host/ble_hs.h"
#include "lwip/inet.h"
#include "lwip/sockets.h"

enum {
    BUTTON = GPIO_NUM_9, UDP_FIRST_US = 4000000, UDP_PERIOD_US = 5000,
    UDP_COUNT = 600, PHASE_US = 2500, DNS_ID = 0xa610, NOTIFY_PERIOD_MS = 60,
};
uint16_t coex_notify_handle;
static atomic_uint subscriber = BLE_HS_CONN_HANDLE_NONE;

static void wait_until(int64_t deadline)
{
    while (esp_timer_get_time() < deadline) {
        vTaskDelay(1);
    }
}

bool coex_fixture_switch(int64_t deadline)
{
    wait_until(deadline);
    return gpio_get_level(BUTTON) == 0;
}

void coex_fixture_init(void)
{
    const gpio_config_t config = {
        .pin_bit_mask = 1ULL << BUTTON,
        .mode = GPIO_MODE_INPUT,
        .pull_up_en = GPIO_PULLUP_ENABLE,
    };
    ESP_ERROR_CHECK(gpio_config(&config));
}

void coex_fixture_subscription(uint16_t connection, uint16_t attribute, bool enabled)
{
    if (attribute != coex_notify_handle) {
        return;
    }
    atomic_store(&subscriber, enabled ? connection : BLE_HS_CONN_HANDLE_NONE);
    printf("R2 subscribe=%u handle=%u us=%lld\n", enabled, attribute, esp_timer_get_time());
}

static void notify_task(void *unused)
{
    uint32_t sent = 0, rejected = 0, sequence = 0;
    TickType_t next = xTaskGetTickCount();
    // The host controls subscription using a real CCCD write. Bearer frames
    // are counted independently, since a successful enqueue is not delivery.
    while (esp_timer_get_time() < 11600000) {
        uint16_t connection = atomic_load(&subscriber);
        if (connection != BLE_HS_CONN_HANDLE_NONE) {
            uint32_t payload = htonl(sequence++);
            struct os_mbuf *packet = ble_hs_mbuf_from_flat(&payload, sizeof(payload));
            if (packet && ble_gatts_notify_custom(connection, coex_notify_handle, packet) == 0) {
                sent++;
            } else {
                rejected++;
            }
        }
        vTaskDelayUntil(&next, pdMS_TO_TICKS(NOTIFY_PERIOD_MS));
    }
    printf("R2 notify sent=%lu rejected=%lu\n", (unsigned long)sent, (unsigned long)rejected);
    vTaskDelete(NULL);
}

static uint32_t sent_at[UDP_COUNT];
static uint32_t rtt[UDP_COUNT];

static int drain_udp(int fd, unsigned count)
{
    int received = 0;
    uint8_t reply[128];
    ssize_t length;
    while ((length = recv(fd, reply, sizeof(reply), MSG_DONTWAIT)) > 0) {
        if (length < 12 || !(reply[2] & 0x80)) {
            continue;
        }
        unsigned sequence = (((unsigned)reply[0] << 8) | reply[1]) - DNS_ID;
        if (sequence < count && sent_at[sequence] && !rtt[sequence]) {
            rtt[sequence] = (uint32_t)esp_timer_get_time() - sent_at[sequence];
            received++;
        }
    }
    return received;
}

// ESP-IDF v5.5.5 esp32c6.rom.coexist.ld binds these functions to the
// ROM's coexistence implementation. Group 0 and selectors 1/5 are the ones
// used by the original R1 image. Only the ROM functions write the timer.
extern void coex_hw_timer_set(unsigned group, unsigned selector, unsigned priority,
                              unsigned second_duration_us, unsigned duration_us);
extern void coex_hw_timer_enable(unsigned group);
extern void coex_hw_timer_disable(unsigned group);

static void timer_sample(unsigned duration, const char *label)
{
    printf("R2 timer sample=%s duration=%u us=%lld clock=%08" PRIx32
           " load=%08" PRIx32 " second=%08" PRIx32 " enable=%08" PRIx32 " disable=%08" PRIx32 "\n",
           label, duration, esp_timer_get_time(), REG_READ(MODEM_LPCON_CLK_CONF_REG),
           REG_READ(0x600af400), REG_READ(0x600af404), REG_READ(0x600af408), REG_READ(0x600af40c));
}

static void timer_trial(unsigned duration, bool cancel)
{
    coex_hw_timer_disable(0);
    coex_hw_timer_set(0, 1, 5, 0, duration);
    coex_hw_timer_enable(0);
    const int64_t start = esp_timer_get_time();
    if (cancel) {
        // Cancel before logging so serial output cannot move the cancel past the load.
        esp_rom_delay_us(1000);
        coex_hw_timer_disable(0);
    }
    timer_sample(duration, cancel ? "cancelled" : "armed");
    wait_until(start + 12000);
    timer_sample(duration, "12ms");
    wait_until(start + 28000);
    timer_sample(duration, "28ms");
    coex_hw_timer_disable(0);
}

static void udp_task(void *unused)
{
    int phase = coex_fixture_switch(3500000) ? PHASE_US : 0;
    const struct sockaddr_in dns = {
        .sin_family = AF_INET,
        .sin_port = htons(53),
        .sin_addr.s_addr = PP_HTONL(LWIP_MAKEU32(10, 0, 2, 3)),
    };
    int fd = socket(AF_INET, SOCK_DGRAM, IPPROTO_UDP);
    if (fd < 0 || connect(fd, (const struct sockaddr *)&dns, sizeof(dns)) < 0) {
        printf("R2 UDP setup failed errno=%d\n", errno);
        if (fd >= 0) {
            close(fd);
        }
        vTaskDelete(NULL);
        return;
    }

    // Standard DNS A query to the restricted AP's local resolver. Fixed
    // payload and transaction-ID seed, with sequence IDs checked in replies.
    uint8_t query[] = {
        0, 0, 1, 0, 0, 1, 0, 0, 0, 0, 0, 0,
        4, 'c', 'o', 'e', 'x', 4, 't', 'e', 's', 't', 0, 0, 1, 0, 1,
    };
    unsigned sent = 0, received = 0;
    printf("R2 UDP begin count=%u period_us=%u phase_us=%d\n", UDP_COUNT, UDP_PERIOD_US, phase);
    for (unsigned i = 0; i < UDP_COUNT; i++) {
        int64_t deadline = UDP_FIRST_US + phase + i * UDP_PERIOD_US;
        while (esp_timer_get_time() < deadline) {
            received += drain_udp(fd, i);
            vTaskDelay(1);
        }
        query[0] = (DNS_ID + i) >> 8;
        query[1] = (uint8_t)(DNS_ID + i);
        sent_at[i] = (uint32_t)esp_timer_get_time();
        if (send(fd, query, sizeof(query), 0) == sizeof(query)) {
            sent++;
        } else {
            sent_at[i] = 0;
        }
    }
    wait_until(UDP_FIRST_US + phase + UDP_COUNT * UDP_PERIOD_US + 200000);
    received += drain_udp(fd, UDP_COUNT);
    printf("R2 UDP done sent=%u received=%u phase_us=%d\n", sent, received, phase);
    printf("R2 UDP guest_rtt_us");
    for (unsigned i = 0; i < UDP_COUNT; i++) {
        if (rtt[i]) {
            printf(" %" PRIu32, rtt[i]);
        }
    }
    printf("\n");
    close(fd);
    // Run independently of measured UDP and ATT traffic. A scripted button
    // selects this probe on the same image after both loads have finished.
    if (coex_fixture_switch(11400000)) {
        coex_module_enable();
        timer_trial(5120, false);
        timer_trial(20480, false);
        timer_trial(20480, true);
        coex_module_disable();
    }
    vTaskDelete(NULL);
}

void coex_fixture_start(bool wifi, bool ble)
{
    if (wifi) {
        ESP_ERROR_CHECK(xTaskCreate(udp_task, "r2_udp", 4096, NULL, 5, NULL) == pdPASS
                        ? ESP_OK : ESP_ERR_NO_MEM);
    }
    if (ble) {
        ESP_ERROR_CHECK(xTaskCreate(notify_task, "r2_notify", 4096, NULL, 5, NULL) == pdPASS
                        ? ESP_OK : ESP_ERR_NO_MEM);
    }
}
