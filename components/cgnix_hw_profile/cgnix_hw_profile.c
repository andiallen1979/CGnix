#include "cgnix_hw_profile.h"

#if defined(__has_include)
#  if __has_include("cgnix_hardware_truth.h")
#    include "cgnix_hardware_truth.h"
#    define CGNIX_HAS_EMBEDDED_HARDWARE_TRUTH 1
#  endif
#endif

#ifndef CGNIX_HAS_EMBEDDED_HARDWARE_TRUTH
#define CGNIX_HAS_EMBEDDED_HARDWARE_TRUTH 0
#endif

bool cgnix_hw_profile_embedded(void)
{
    return CGNIX_HAS_EMBEDDED_HARDWARE_TRUTH != 0;
}

const char *cgnix_hw_profile_json(void)
{
#if CGNIX_HAS_EMBEDDED_HARDWARE_TRUTH
    return cgnix_hardware_truth_json;
#else
    return NULL;
#endif
}

size_t cgnix_hw_profile_json_length(void)
{
#if CGNIX_HAS_EMBEDDED_HARDWARE_TRUTH
    return cgnix_hardware_truth_json_length;
#else
    return 0;
#endif
}

const char *cgnix_hw_profile_target_id(void)
{
#if CGNIX_HAS_EMBEDDED_HARDWARE_TRUTH
    return CGNIX_HARDWARE_TRUTH_TARGET_ID;
#else
    return NULL;
#endif
}

const char *cgnix_hw_profile_sha256(void)
{
#if CGNIX_HAS_EMBEDDED_HARDWARE_TRUTH
    return CGNIX_HARDWARE_TRUTH_SHA256;
#else
    return NULL;
#endif
}

const char *cgnix_hw_profile_build_id(void)
{
#if CGNIX_HAS_EMBEDDED_HARDWARE_TRUTH
    return CGNIX_HARDWARE_TRUTH_BUILD_ID;
#else
    return NULL;
#endif
}
