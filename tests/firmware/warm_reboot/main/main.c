#include <stdbool.h>
#include <stdint.h>
#include <stdio.h>
#include "esp_attr.h"
#include "esp_check.h"
#include "soc/rtc.h"
#include "esp_rom_sys.h"
#include "esp_system.h"
#include "esp_task_wdt.h"
#include "freertos/FreeRTOS.h"
#include "freertos/task.h"
#include "hal/wdt_hal.h"
#include "soc/soc.h"
#if CONFIG_IDF_TARGET_ESP32C6
#include "soc/lp_aon_reg.h"
#define STORE_REG LP_AON_STORE7_REG
#else
#include "soc/rtc_cntl_reg.h"
#define STORE_REG RTC_CNTL_STORE7_REG
#endif

static RTC_NOINIT_ATTR uint32_t cookie;
static RTC_NOINIT_ATTR unsigned count;
static const uint32_t magic = 0x51ab57ad;
static const uint32_t store_magic = 0x17a5c0de;

enum reset_kind {
    RESTART, SW_SYSTEM, MWDT0, TWDT, IWDT, RWDT_CORE, RWDT_SYSTEM, RESET_KINDS,
};

static const char *const names[] = {
    "restart", "sw-system", "mwdt0", "twdt", "iwdt", "rwdt-core", "rwdt-system",
};

static void arm(wdt_inst_t unit, unsigned prescale, uint32_t ticks, wdt_stage_action_t action)
{
    wdt_hal_context_t wdt;
    wdt_hal_init(&wdt, unit, prescale, false);
    wdt_hal_write_protect_disable(&wdt);
    wdt_hal_config_stage(&wdt, WDT_STAGE0, ticks, action);
    wdt_hal_feed(&wdt);
    wdt_hal_enable(&wdt);
    wdt_hal_write_protect_enable(&wdt);
}

void app_main(void)
{
    const unsigned raw = esp_rom_get_reset_reason(0);
    const unsigned reason = esp_reset_reason();
    if (raw == 1 && cookie != magic) {
        cookie = magic;
        count = 0;
    }
    if (cookie != magic || count > 2 * RESET_KINDS) {
        printf("WARM_BAD_RTC cookie=%08lx count=%u raw=%u\n", (unsigned long)cookie, count, raw);
        return;
    }
    printf("WARM_BOOT count=%u raw=%u idf=%u store=%08lx\n",
           count, raw, reason, (unsigned long)REG_READ(STORE_REG));
    if (count == 2 * RESET_KINDS) {
        puts("WARM_DONE");
        return;
    }
    const enum reset_kind kind = count / 2;
    REG_WRITE(STORE_REG, store_magic ^ count);
    ++count;
    printf("WARM_TRIGGER kind=%s count=%u\n", names[kind], count);
    fflush(stdout);
    vTaskDelay(pdMS_TO_TICKS(40));

    switch (kind) {
    case RESTART:
        esp_restart();
        break;
    case SW_SYSTEM:
        esp_rom_software_reset_system();
        break;
    case MWDT0:
        arm(WDT_MWDT0, 80, 100000, WDT_STAGE_ACTION_RESET_SYSTEM);
        break;
    case TWDT: {
        const esp_task_wdt_config_t config = {
            .timeout_ms = 150, .idle_core_mask = 0, .trigger_panic = true,
        };
        ESP_ERROR_CHECK(esp_task_wdt_init(&config));
        ESP_ERROR_CHECK(esp_task_wdt_add(NULL));
        break;
    }
    case IWDT:
        portDISABLE_INTERRUPTS();
        for (;;) { __asm__ __volatile__("nop"); }
    case RWDT_CORE:
    case RWDT_SYSTEM:
        arm(WDT_RWDT, 0, rtc_clk_slow_freq_get_hz() / 5,
            kind == RWDT_CORE ? WDT_STAGE_ACTION_RESET_SYSTEM : WDT_STAGE_ACTION_RESET_RTC);
        break;
    default:
        abort();
    }
    for (;;) {
        vTaskDelay(pdMS_TO_TICKS(10));
    }
}
