#include <stdio.h>
#include "esp_attr.h"
#include "esp_cpu.h"
#include "esp_rom_sys.h"
#include "esp_system.h"
#include "esp_private/esp_clk.h"
#include "esp_private/periph_ctrl.h"
#include "freertos/FreeRTOS.h"
#include "freertos/task.h"
#include "hal/wdt_hal.h"
#include "rom/ets_sys.h"
#include "soc/soc.h"
#include "soc/timer_group_reg.h"

static RTC_NOINIT_ATTR uint32_t sent;
static RTC_NOINIT_ATTR volatile uint32_t app_boots;
static RTC_NOINIT_ATTR volatile uint32_t app_boot_core;
static volatile uint32_t app_parked;

static void park_app(void *arg)
{
    portDISABLE_INTERRUPTS();
    app_parked = 1;
    for (;;) {
        __asm__ __volatile__("waiti 15");
    }
}

/* The mask ROM calls this on the restarted APP CPU through its boot address. */
static void IRAM_ATTR app_reset_entry(void)
{
    app_boot_core = esp_cpu_get_core_id();
    app_boots++;
    for (;;) {
        __asm__ __volatile__("waiti 15");
    }
}

void app_main(void)
{
    const unsigned pro = esp_rom_get_reset_reason(0);
    const unsigned app = esp_rom_get_reset_reason(1);
    printf("MWDT1_APP_PROBE_BOOT pro=%u app=%u idf=%u\n", pro, app, esp_reset_reason());
    if (sent == 0xa8071735) {
        puts("MWDT1_APP_PROBE_UNEXPECTED_PRO_REBOOT");
        fflush(stdout);
        return;
    }
    sent = 0xa8071735;
    app_boots = 0;
    app_boot_core = UINT32_MAX;
    if (xTaskCreatePinnedToCore(park_app, "park_app", 2048, NULL, configMAX_PRIORITIES - 1,
                                NULL, 1) != pdPASS) {
        puts("MWDT1_APP_PROBE_ERROR park_task");
        return;
    }
    for (int i = 0; !app_parked && i < 20; i++) {
        vTaskDelay(1);
    }
    if (!app_parked) {
        puts("MWDT1_APP_PROBE_ERROR app_not_parked");
        return;
    }
    ets_set_appcpu_boot_addr((uint32_t)(uintptr_t)app_reset_entry);
    printf("MWDT1_APP_PROBE_ARM action=cpu_reset app_boots=%lu\n", (unsigned long)app_boots);
    fflush(stdout);

    periph_module_enable(PERIPH_TIMG1_MODULE);
    wdt_hal_context_t wdt;
    wdt_hal_init(&wdt, WDT_MWDT1, 80, false);
    wdt_hal_write_protect_disable(&wdt);
    wdt_hal_config_stage(&wdt, WDT_STAGE0, 100000, WDT_STAGE_ACTION_RESET_CPU);
    const uint32_t budget = esp_clk_cpu_freq() / 2;
    portDISABLE_INTERRUPTS();
    wdt_hal_feed(&wdt);
    wdt_hal_enable(&wdt);
    wdt_hal_write_protect_enable(&wdt);

    /* Only RTC memory and the local cycle counter are read after arming. */
    const uint32_t start = esp_cpu_get_cycle_count();
    while (app_boots == 0 && esp_cpu_get_cycle_count() - start < budget) {
    }
    const uint32_t boots = app_boots;
    const uint32_t boot_core = app_boot_core;
    portENABLE_INTERRUPTS();
    printf("MWDT1_APP_PROBE_OBS pro=%u app=%u app_boots=%lu boot_core=%lu\n",
           esp_rom_get_reset_reason(0), esp_rom_get_reset_reason(1), (unsigned long)boots,
           (unsigned long)boot_core);
    fflush(stdout);
}
