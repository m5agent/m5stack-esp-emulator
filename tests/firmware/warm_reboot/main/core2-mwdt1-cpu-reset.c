#include <stdio.h>
#include "esp_attr.h"
#include "esp_rom_sys.h"
#include "esp_system.h"
#include "esp_private/periph_ctrl.h"
#include "freertos/FreeRTOS.h"
#include "freertos/task.h"
#include "hal/wdt_hal.h"
#include "soc/soc.h"
#include "soc/timer_group_reg.h"

static RTC_NOINIT_ATTR uint32_t sent;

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
    puts("MWDT1_APP_PROBE_ARM action=cpu_reset");
    fflush(stdout);
    periph_module_enable(PERIPH_TIMG1_MODULE);
    wdt_hal_context_t wdt;
    wdt_hal_init(&wdt, WDT_MWDT1, 80, false);
    wdt_hal_write_protect_disable(&wdt);
    wdt_hal_config_stage(&wdt, WDT_STAGE0, 100000, WDT_STAGE_ACTION_RESET_CPU);
    wdt_hal_feed(&wdt);
    wdt_hal_enable(&wdt);
    wdt_hal_write_protect_enable(&wdt);
    printf("MWDT1_APP_PROBE_CONFIG config=%08lx\n", (unsigned long)REG_READ(TIMG_WDTCONFIG0_REG(1)));
    fflush(stdout);
    for (int i = 0; i < 40; i++) {
        vTaskDelay(pdMS_TO_TICKS(25));
        const unsigned observed = esp_rom_get_reset_reason(1);
        if (observed != app) {
            printf("MWDT1_APP_PROBE_OBS pro=%u app=%u\n", esp_rom_get_reset_reason(0), observed);
            fflush(stdout);
            break;
        }
    }
}
