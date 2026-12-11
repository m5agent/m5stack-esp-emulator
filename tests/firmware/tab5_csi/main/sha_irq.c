/* SPDX-License-Identifier: Apache-2.0 */
#include <inttypes.h>
#include <stdio.h>
#include <string.h>

#include "esp_attr.h"
#include "esp_cache.h"
#include "esp_crypto_shared_gdma.h"
#include "esp_intr_alloc.h"
#include "freertos/FreeRTOS.h"
#include "freertos/task.h"
#include "hal/sha_ll.h"
#include "sha/sha_core.h"
#include "soc/interrupts.h"

DMA_ATTR static uint8_t message[192] __attribute__((aligned(64)));
DMA_ATTR static crypto_dma_desc_t descriptors[2] __attribute__((aligned(64)));
static volatile uint32_t callbacks;

static void sha_done(void *arg)
{
    REG_WRITE(SHA_CLEAR_IRQ_REG, SHA_CLEAR_INTERRUPT);
    ++callbacks;
    BaseType_t wake = pdFALSE;
    vTaskNotifyGiveFromISR((TaskHandle_t)arg, &wake);
    if (wake) {
        portYIELD_FROM_ISR();
    }
}

void check_sha_dma_irq(void)
{
    const size_t lengths[] = {55, 56, 64, 119, 120};
    intr_handle_t intr;
    esp_sha_acquire_hardware();
    REG_WRITE(SHA_CLEAR_IRQ_REG, SHA_CLEAR_INTERRUPT);
    ESP_ERROR_CHECK(esp_intr_alloc(ETS_SHA_INTR_SOURCE, ESP_INTR_FLAG_LEVEL1, sha_done,
                                  xTaskGetCurrentTaskHandle(), &intr));
    REG_WRITE(SHA_IRQ_ENA_REG, SHA_INTERRUPT_ENA);

    for (size_t n = 0; n < sizeof(lengths) / sizeof(lengths[0]); ++n) {
        const size_t len = lengths[n];
        const size_t padded = (len + 9 + 63) & ~(size_t)63;
        memset(message, 0, padded);
        for (size_t i = 0; i < len; ++i) {
            message[i] = (uint8_t)(i * 29 + 7);
        }
        message[len] = 0x80;
        message[padded - 2] = (uint8_t)(len * 8 >> 8);
        message[padded - 1] = (uint8_t)(len * 8);

        const unsigned count = len == 120 ? 2 : 1;
        const size_t first = count == 1 ? padded : 64;
        descriptors[0] = (crypto_dma_desc_t){
            .dw0 = {.size = first, .length = first, .owner = 1, .suc_eof = count == 1},
            .buffer = message, .next = count == 1 ? NULL : &descriptors[1],
        };
        descriptors[1] = (crypto_dma_desc_t){
            .dw0 = {.size = padded - first, .length = padded - first, .owner = 1, .suc_eof = 1},
            .buffer = message + first,
        };
        const int sync = ESP_CACHE_MSYNC_FLAG_DIR_C2M | ESP_CACHE_MSYNC_FLAG_UNALIGNED;
        ESP_ERROR_CHECK(esp_cache_msync(message, padded, sync));
        ESP_ERROR_CHECK(esp_cache_msync(descriptors, count * sizeof(descriptors[0]), sync));

        sha_ll_set_mode(SHA2_256);
        sha_ll_set_block_num(padded / 64);
        ESP_ERROR_CHECK(esp_crypto_shared_gdma_start_axi_ahb(descriptors, NULL, GDMA_TRIG_PERIPH_SHA));
        REG_WRITE(SHA_DMA_START_REG, 0);
        REG_WRITE(SHA_DMA_CONTINUE_REG, 0);
        vTaskDelay(1);
        ESP_ERROR_CHECK(callbacks == n && !sha_ll_busy() ? ESP_OK : ESP_ERR_INVALID_RESPONSE);
        sha_ll_start_dma();
        const uint32_t notifications = ulTaskNotifyTake(pdTRUE, pdMS_TO_TICKS(1000));
        vTaskDelay(1);
        ESP_ERROR_CHECK(notifications == 1 && callbacks == n + 1 && !sha_ll_busy() ?
                        ESP_OK : ESP_ERR_INVALID_RESPONSE);

        uint32_t digest[8];
        sha_ll_read_digest(SHA2_256, digest, 8);
        const uint8_t *bytes = (const uint8_t *)digest;
        printf("TAB5_CSI_SHA_IRQ bytes=%zu desc=%u callbacks=%" PRIu32 " sha256=", len, count, callbacks);
        for (size_t i = 0; i < sizeof(digest); ++i) {
            printf("%02x", bytes[i]);
        }
        puts("");
    }
    puts("TAB5_CSI_SHA_ZERO_STROBES_OK");
    REG_WRITE(SHA_IRQ_ENA_REG, 0);
    ESP_ERROR_CHECK(esp_intr_free(intr));
    esp_sha_release_hardware();
}
