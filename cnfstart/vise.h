#ifndef VISE_H
#define VISE_H

#include <stddef.h>
#include <stdint.h>

#ifdef __cplusplus
extern "C" {
#endif

#define VISE_ABI_MAJOR 1
#define VISE_ABI_MINOR 7

#if defined(_WIN32)
#  define VISE_CALL __cdecl
#  ifdef VISE_BUILDING_CORE
#    define VISE_EXPORT __declspec(dllexport)
#  else
#    define VISE_EXPORT __declspec(dllimport)
#  endif
#  define VISE_PLUGIN_EXPORT __declspec(dllexport)
#else
#  define VISE_CALL
#  if defined(VISE_BUILDING_CORE)
#    define VISE_EXPORT __attribute__((visibility("default")))
#  else
#    define VISE_EXPORT
#  endif
#  define VISE_PLUGIN_EXPORT __attribute__((visibility("default")))
#endif

typedef enum vise_status {
    VISE_OK = 0,
    VISE_ERR_INVALID_ARG = 1,
    VISE_ERR_ABI_MISMATCH = 2,
    VISE_ERR_NOT_SUPPORTED = 3,
    VISE_ERR_ALREADY_REGISTERED = 4,
    VISE_ERR_OUT_OF_MEMORY = 5,
    VISE_ERR_NOT_FOUND = 6,
    VISE_ERR_UNAVAILABLE = 7,
    VISE_ERR_INTERNAL = 8
} vise_status_t;

typedef struct vise_str_view {
    const char *data;
    size_t len;
} vise_str_view_t;

typedef struct vise_handle {
    uint32_t id;
    uint32_t generation;
} vise_handle_t;

typedef enum vise_log_level {
    VISE_LOG_TRACE = 0,
    VISE_LOG_DEBUG = 1,
    VISE_LOG_INFO = 2,
    VISE_LOG_WARN = 3,
    VISE_LOG_ERROR = 4
} vise_log_level_t;

#define VISE_LOG_HISTORY_LINES      512u
#define VISE_LOG_HISTORY_LINE_BYTES 2048u

typedef void (VISE_CALL *vise_log_line_fn)(
    void *user,
    uint64_t sequence,
    vise_log_level_t level,
    vise_str_view_t message);

typedef void (VISE_CALL *vise_tick_fn)(void *user, double dt_seconds);

typedef void (VISE_CALL *vise_ui_fn)(void *user);

#define VISE_EVENT_MAX_NAME_BYTES    128u
#define VISE_EVENT_MAX_PAYLOAD_BYTES 32768u

enum {
    VISE_EVENT_EMIT_NONE         = 0u,

    VISE_EVENT_EMIT_DEFERRED     = 1u << 0u,

    VISE_EVENT_EMIT_EXCLUDE_SELF = 1u << 1u
};

typedef void (VISE_CALL *vise_event_fn)(
    void *user,
    vise_str_view_t name,
    vise_str_view_t payload_json);

typedef void (VISE_CALL *vise_script_fn)(void *user);

enum {
    VISE_TEXT_ALIGN_LEFT   = 0,
    VISE_TEXT_ALIGN_CENTER = 1,
    VISE_TEXT_ALIGN_RIGHT  = 2
};

typedef struct vise_draw_api_v1 {
    uint32_t size;
    void *ctx;
    float viewport_width;
    float viewport_height;

    void (VISE_CALL *draw_rect)(
        void *ctx,
        float x, float y, float w, float h,
        float r, float g, float b, float a,
        float rounding);

    void (VISE_CALL *draw_rect_outline)(
        void *ctx,
        float x, float y, float w, float h,
        float r, float g, float b, float a,
        float rounding, float thickness);

    void (VISE_CALL *draw_line)(
        void *ctx,
        float x1, float y1, float x2, float y2,
        float r, float g, float b, float a,
        float thickness);

    void (VISE_CALL *draw_text)(
        void *ctx,
        float x, float y,
        vise_str_view_t text,
        float font_scale,
        float r, float g, float b, float a,
        int32_t align);

    void (VISE_CALL *measure_text)(
        void *ctx,
        vise_str_view_t text,
        float font_scale,
        float *out_width,
        float *out_height);
} vise_draw_api_v1;

typedef void (VISE_CALL *vise_hud_fn)(
    void *user,
    const vise_draw_api_v1 *draw);

enum {
    VISE_KEY_MOD_NONE   = 0u,
    VISE_KEY_MOD_SHIFT  = 1u << 0u,
    VISE_KEY_MOD_CTRL   = 1u << 1u,
    VISE_KEY_MOD_ALT    = 1u << 2u,
    VISE_KEY_MOD_REPEAT = 1u << 3u
};

typedef void (VISE_CALL *vise_key_fn)(
    void *user,
    uint32_t vk_code,
    int32_t down,
    uint32_t modifiers);

#define VISE_PAUSE_ENTRY_MAX_LABEL_BYTES 255u

typedef enum vise_pause_command_kind {
    VISE_PAUSE_CMD_UNKNOWN = 0,
    VISE_PAUSE_CMD_ACCEPT  = 1
} vise_pause_command_kind_t;

typedef struct vise_pause_command_v1 {
    uint32_t size;
    uint32_t kind;
    uint64_t event_rva;
    void *router;
    void *event;
} vise_pause_command_v1;

typedef int32_t (VISE_CALL *vise_pause_select_fn)(
    void *user,
    vise_handle_t entry);

typedef int32_t (VISE_CALL *vise_pause_command_fn)(
    void *user,
    vise_handle_t entry,
    const vise_pause_command_v1 *command);

typedef struct vise_pause_entry_desc_v1 {
    uint32_t size;
    uint32_t flags;
    vise_str_view_t label;
    vise_pause_select_fn on_select;
    vise_pause_command_fn on_command;
    void *user;
} vise_pause_entry_desc_v1;

#define VISE_HOOK_MAX_EXPECTED_BYTES 32u

typedef struct vise_hook_desc_v1 {
    uint32_t size;
    uint32_t flags;
    uint64_t target_rva;
    void *detour;
    void **original;
    const uint8_t *expected;
    uint32_t expected_len;
    uint32_t reserved;
} vise_hook_desc_v1;

#define VISE_NATIVE_MAX_ARGS    32u
#define VISE_NATIVE_MAX_RETURNS 4u

typedef struct vise_native_ctx_v1 {
    uint32_t size;
    uint32_t arg_count;
    uint32_t return_count;
    uint32_t flags;
    uint64_t args[VISE_NATIVE_MAX_ARGS];
    uint64_t returns[VISE_NATIVE_MAX_RETURNS];
} vise_native_ctx_v1;

typedef struct vise_target_image_info_v1 {
    uint32_t size;
    uint32_t coff_timestamp;
    uint64_t base_address;
    uint64_t image_size;
    vise_str_view_t build;
} vise_target_image_info_v1;

typedef struct vise_host_api_v1 {
    uint32_t size;
    uint16_t abi_major;
    uint16_t abi_minor;
    void *ctx;

    void (VISE_CALL *log)(
        void *ctx,
        vise_log_level_t level,
        vise_str_view_t message);

    vise_status_t (VISE_CALL *register_tick)(
        void *ctx,
        vise_tick_fn fn,
        void *user,
        vise_handle_t *out_handle);

    vise_status_t (VISE_CALL *unregister_tick)(
        void *ctx,
        vise_handle_t handle);

    vise_status_t (VISE_CALL *query_capability)(
        void *ctx,
        vise_str_view_t name,
        int32_t *out_present);

    vise_status_t (VISE_CALL *register_ui)(
        void *ctx,
        vise_str_view_t tab_name,
        vise_ui_fn fn,
        void *user,
        vise_handle_t *out_handle);

    vise_status_t (VISE_CALL *unregister_ui)(
        void *ctx,
        vise_handle_t handle);

    vise_status_t (VISE_CALL *invoke_native)(
        void *ctx,
        uint64_t native_hash,
        vise_native_ctx_v1 *call_ctx);

    vise_status_t (VISE_CALL *invoke_interface)(
        void *ctx,
        uint32_t type_id,
        uint32_t method_slot,
        vise_native_ctx_v1 *call_ctx);

    vise_status_t (VISE_CALL *resolve_native_name)(
        void *ctx,
        vise_str_view_t name,
        uint64_t *out_hash);

    vise_status_t (VISE_CALL *is_menu_open)(
        void *ctx,
        int32_t *out_open);

    vise_status_t (VISE_CALL *target_image)(
        void *ctx,
        vise_target_image_info_v1 *out_info);

    vise_status_t (VISE_CALL *subscribe_event)(
        void *ctx,
        vise_str_view_t name,
        vise_event_fn fn,
        void *user,
        vise_handle_t *out_handle);

    vise_status_t (VISE_CALL *unsubscribe_event)(
        void *ctx,
        vise_handle_t handle);

    vise_status_t (VISE_CALL *emit_event)(
        void *ctx,
        vise_str_view_t name,
        vise_str_view_t payload_json,
        uint32_t flags);

    vise_status_t (VISE_CALL *register_script)(
        void *ctx,
        vise_script_fn fn,
        void *user,
        vise_handle_t *out_handle);

    vise_status_t (VISE_CALL *unregister_script)(
        void *ctx,
        vise_handle_t handle);

    vise_status_t (VISE_CALL *script_wait)(
        void *ctx,
        double ms);

    vise_status_t (VISE_CALL *register_hud)(
        void *ctx,
        vise_hud_fn fn,
        void *user,
        vise_handle_t *out_handle);

    vise_status_t (VISE_CALL *unregister_hud)(
        void *ctx,
        vise_handle_t handle);

    vise_status_t (VISE_CALL *register_key)(
        void *ctx,
        vise_key_fn fn,
        void *user,
        vise_handle_t *out_handle);

    vise_status_t (VISE_CALL *unregister_key)(
        void *ctx,
        vise_handle_t handle);

    vise_status_t (VISE_CALL *register_pause_entry)(
        void *ctx,
        const vise_pause_entry_desc_v1 *desc,
        vise_handle_t *out_handle);

    vise_status_t (VISE_CALL *unregister_pause_entry)(
        void *ctx,
        vise_handle_t handle);

    vise_status_t (VISE_CALL *set_pause_page_active)(
        void *ctx,
        vise_handle_t handle,
        int32_t active);

    vise_status_t (VISE_CALL *return_to_pause_entry)(
        void *ctx,
        vise_handle_t handle);

    vise_status_t (VISE_CALL *register_hook)(
        void *ctx,
        const vise_hook_desc_v1 *desc,
        vise_handle_t *out_handle);

    vise_status_t (VISE_CALL *unregister_hook)(
        void *ctx,
        vise_handle_t handle);

    vise_status_t (VISE_CALL *read_log)(
        void *ctx,
        uint64_t after_sequence,
        vise_log_line_fn fn,
        void *user,
        uint64_t *out_last_sequence);
} vise_host_api_v1;

typedef struct vise_plugin_info_v1 {
    uint32_t size;
    uint16_t abi_major;
    uint16_t abi_minor;
    vise_str_view_t name;
    vise_str_view_t version;
    vise_str_view_t author;
} vise_plugin_info_v1;

typedef vise_status_t (VISE_CALL *vise_plugin_entry_fn)(
    const vise_host_api_v1 *host,
    vise_plugin_info_v1 *info);

typedef void (VISE_CALL *vise_plugin_shutdown_fn)(const vise_host_api_v1 *host);

#ifdef __cplusplus
#define VISE_PLUGIN_ENTRY_LINKAGE extern "C"
#else
#define VISE_PLUGIN_ENTRY_LINKAGE
#endif

#define VISE_PLUGIN_ENTRY \
    VISE_PLUGIN_ENTRY_LINKAGE VISE_PLUGIN_EXPORT vise_status_t VISE_CALL vise_plugin_init

#define VISE_PLUGIN_SHUTDOWN \
    VISE_PLUGIN_ENTRY_LINKAGE VISE_PLUGIN_EXPORT void VISE_CALL vise_plugin_shutdown

static inline int vise_handle_valid(vise_handle_t handle)
{
    return handle.id != 0;
}

static inline int vise_host_compatible(const vise_host_api_v1 *host)
{
    if (!host || host->size < sizeof(vise_host_api_v1))
        return 0;
    if (host->abi_major != VISE_ABI_MAJOR)
        return 0;
#if VISE_ABI_MINOR > 0
    if (host->abi_minor < VISE_ABI_MINOR)
        return 0;
#endif
    return 1;
}

static inline const char *vise_status_name(vise_status_t status)
{
    switch (status) {
    case VISE_OK:                    return "ok";
    case VISE_ERR_INVALID_ARG:       return "invalid_arg";
    case VISE_ERR_ABI_MISMATCH:      return "abi_mismatch";
    case VISE_ERR_NOT_SUPPORTED:     return "not_supported";
    case VISE_ERR_ALREADY_REGISTERED: return "already_registered";
    case VISE_ERR_OUT_OF_MEMORY:     return "out_of_memory";
    case VISE_ERR_NOT_FOUND:         return "not_found";
    case VISE_ERR_UNAVAILABLE:       return "unavailable";
    case VISE_ERR_INTERNAL:          return "internal";
    default:                         return "unknown";
    }
}

#ifdef __cplusplus
}
#endif

#endif
