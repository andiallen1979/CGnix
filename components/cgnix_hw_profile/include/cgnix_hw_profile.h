#pragma once

#include <stdbool.h>
#include <stddef.h>

#ifdef __cplusplus
extern "C" {
#endif

/*
 * Read-only access to the hardware truth sheet embedded by the profile build
 * pipeline. The returned JSON and identifiers have static lifetime and must
 * never be modified.
 *
 * A NULL JSON pointer / false result means the image was built without an
 * attested v2 hardware truth sheet (for example, a legacy/direct-IDF build).
 */
bool cgnix_hw_profile_embedded(void);
const char *cgnix_hw_profile_json(void);
size_t cgnix_hw_profile_json_length(void);
const char *cgnix_hw_profile_target_id(void);
const char *cgnix_hw_profile_sha256(void);
const char *cgnix_hw_profile_build_id(void);

#ifdef __cplusplus
}
#endif
