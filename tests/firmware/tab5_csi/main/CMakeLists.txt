idf_component_register(SRCS "main.c" INCLUDE_DIRS "."
                       REQUIRES esp_driver_cam esp_driver_i2c mbedtls)

if(TAB5_CSI_ZERO_BLOCK_TS)
    target_compile_definitions(${COMPONENT_LIB} PRIVATE TAB5_CSI_ZERO_BLOCK_TS=1)
endif()
if(TAB5_CSI_SHA_IRQ)
    if(NOT CONFIG_MBEDTLS_HARDWARE_SHA)
        message(FATAL_ERROR "TAB5_CSI_SHA_IRQ requires CONFIG_MBEDTLS_HARDWARE_SHA")
    endif()
    target_sources(${COMPONENT_LIB} PRIVATE "sha_irq.c")
    target_compile_definitions(${COMPONENT_LIB} PRIVATE TAB5_CSI_SHA_IRQ=1)
endif()
