if(MWDT1_CPU_PROBE)
    set(source "core2-mwdt1-cpu-reset.c")
else()
    set(source "main.c")
endif()
idf_component_register(SRCS "${source}" INCLUDE_DIRS "."
                       PRIV_REQUIRES esp_system esp_hw_support esp_timer hal)
