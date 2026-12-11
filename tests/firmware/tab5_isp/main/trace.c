/* SPDX-License-Identifier: Apache-2.0 */
#include <stdio.h>

#include "driver/isp.h"
#include "esp_cam_ctlr.h"
#include "esp_cam_ctlr_csi.h"
#include "esp_cam_sensor.h"

/* Wrap calls across component boundaries. The SDK and esp_video sources
 * remain registry originals; every wrapper calls the real driver. */
#define TRACE(name, args, values)                                         \
    esp_err_t __real_##name args;                                          \
    esp_err_t __wrap_##name args {                                         \
        puts("TAB5_ISP begin " #name);                                     \
        esp_err_t result = __real_##name values;                           \
        printf("TAB5_ISP end " #name " rc=%#x\n", result);                  \
        return result;                                                    \
    }

TRACE(esp_cam_new_csi_ctlr, (const esp_cam_ctlr_csi_config_t *cfg, esp_cam_ctlr_handle_t *cam), (cfg, cam))
TRACE(esp_cam_ctlr_register_event_callbacks,
      (esp_cam_ctlr_handle_t cam, const esp_cam_ctlr_evt_cbs_t *cbs, void *data), (cam, cbs, data))
TRACE(esp_cam_ctlr_enable, (esp_cam_ctlr_handle_t cam), (cam))
TRACE(esp_cam_ctlr_start, (esp_cam_ctlr_handle_t cam), (cam))
TRACE(esp_cam_ctlr_stop, (esp_cam_ctlr_handle_t cam), (cam))
TRACE(esp_cam_ctlr_disable, (esp_cam_ctlr_handle_t cam), (cam))
TRACE(esp_cam_ctlr_del, (esp_cam_ctlr_handle_t cam), (cam))
TRACE(esp_isp_new_processor, (const esp_isp_processor_cfg_t *cfg, isp_proc_handle_t *proc), (cfg, proc))
TRACE(esp_isp_register_event_callbacks,
      (isp_proc_handle_t proc, const esp_isp_evt_cbs_t *cbs, void *data), (proc, cbs, data))
TRACE(esp_isp_enable, (isp_proc_handle_t proc), (proc))
TRACE(esp_isp_disable, (isp_proc_handle_t proc), (proc))
TRACE(esp_isp_del_processor, (isp_proc_handle_t proc), (proc))
TRACE(esp_isp_color_configure,
      (isp_proc_handle_t proc, const esp_isp_color_config_t *config), (proc, config))
TRACE(esp_isp_color_enable, (isp_proc_handle_t proc), (proc))
TRACE(esp_isp_color_disable, (isp_proc_handle_t proc), (proc))
TRACE(esp_isp_gamma_configure,
      (isp_proc_handle_t proc, color_component_t channel, const isp_gamma_curve_points_t *points),
      (proc, channel, points))
TRACE(esp_isp_gamma_enable, (isp_proc_handle_t proc), (proc))
TRACE(esp_isp_gamma_disable, (isp_proc_handle_t proc), (proc))
TRACE(esp_cam_sensor_ioctl, (esp_cam_sensor_device_t *sensor, uint32_t command, void *arg), (sensor, command, arg))

TRACE(esp_isp_ae_env_detector_register_event_callbacks,
      (isp_ae_ctlr_t ctlr, const esp_isp_ae_env_detector_evt_cbs_t *cbs, void *data), (ctlr, cbs, data))
TRACE(esp_isp_af_env_detector_register_event_callbacks,
      (isp_af_ctlr_t ctlr, const esp_isp_af_env_detector_evt_cbs_t *cbs, void *data), (ctlr, cbs, data))
TRACE(esp_isp_awb_register_event_callbacks,
      (isp_awb_ctlr_t ctlr, const esp_isp_awb_cbs_t *cbs, void *data), (ctlr, cbs, data))
TRACE(esp_isp_hist_register_event_callbacks,
      (isp_hist_ctlr_t ctlr, const esp_isp_hist_cbs_t *cbs, void *data), (ctlr, cbs, data))

#define TRACE_STATS(kind)                                                                     \
    TRACE(esp_isp_new_##kind##_controller,                                                     \
          (isp_proc_handle_t proc, const esp_isp_##kind##_config_t *cfg,                       \
           isp_##kind##_ctlr_t *controller), (proc, cfg, controller))                          \
    TRACE(esp_isp_##kind##_controller_enable, (isp_##kind##_ctlr_t controller), (controller))   \
    TRACE(esp_isp_##kind##_controller_start_continuous_statistics,                             \
          (isp_##kind##_ctlr_t controller), (controller))                                       \
    TRACE(esp_isp_##kind##_controller_stop_continuous_statistics,                              \
          (isp_##kind##_ctlr_t controller), (controller))                                       \
    TRACE(esp_isp_##kind##_controller_disable, (isp_##kind##_ctlr_t controller), (controller))  \
    TRACE(esp_isp_del_##kind##_controller, (isp_##kind##_ctlr_t controller), (controller))

TRACE_STATS(ae)
TRACE_STATS(awb)
TRACE_STATS(af)
TRACE_STATS(hist)
