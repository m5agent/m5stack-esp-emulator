idf_component_register(SRCS "main.c" "trace.c" INCLUDE_DIRS "."
                       REQUIRES esp_driver_i2c esp_driver_cam esp_driver_isp mbedtls WHOLE_ARCHIVE)

set(traced_calls esp_cam_new_csi_ctlr esp_cam_ctlr_register_event_callbacks
                 esp_cam_ctlr_enable esp_cam_ctlr_start esp_cam_ctlr_stop
                 esp_cam_ctlr_disable esp_cam_ctlr_del esp_cam_sensor_ioctl
                 esp_isp_new_processor esp_isp_register_event_callbacks
                 esp_isp_enable esp_isp_disable esp_isp_del_processor
                 esp_isp_color_configure esp_isp_color_enable esp_isp_color_disable
                 esp_isp_gamma_configure esp_isp_gamma_enable esp_isp_gamma_disable
                 esp_isp_ae_env_detector_register_event_callbacks
                 esp_isp_af_env_detector_register_event_callbacks
                 esp_isp_awb_register_event_callbacks esp_isp_hist_register_event_callbacks)
foreach(kind IN ITEMS ae awb af hist)
    list(APPEND traced_calls esp_isp_new_${kind}_controller esp_isp_${kind}_controller_enable
         esp_isp_${kind}_controller_start_continuous_statistics
         esp_isp_${kind}_controller_stop_continuous_statistics
         esp_isp_${kind}_controller_disable esp_isp_del_${kind}_controller)
endforeach()
foreach(call IN LISTS traced_calls)
    target_link_libraries(${COMPONENT_LIB} INTERFACE "-Wl,--wrap=${call}")
endforeach()
