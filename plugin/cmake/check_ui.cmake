# Wardrobe Studio: the one-UI rule, checked on every build (cmake -P, run from CMakeLists.txt).
# Only src/ui.cpp may draw, and nothing may call ViceHook's showNotification (ViceHook's own toast, its style, not ours).
# Every colour and size lives in src/theme.h. See UI.md.
file(GLOB sources "${SRC}/*.cpp" "${SRC}/*.h")
set(bad "")
foreach(f IN LISTS sources)
  get_filename_component(name "${f}" NAME)
  file(READ "${f}" body)
  if(body MATCHES "showNotification[ \t]*\\(")
    list(APPEND bad "${name}: showNotification (use ws::notify)")
  endif()
  if(NOT name STREQUAL "ui.cpp" AND NOT name STREQUAL "toaststyle.h" AND body MATCHES "(drawRect|drawText|drawImage|drawRound|drawGradient|drawCircle|drawLine|drawPolygon|drawShadow|pushTransform|pushClip|loadFont|createTexture)[ \t]*\\(")
    list(APPEND bad "${name}: draws outside ui.cpp")
  endif()
endforeach()
if(bad)
  list(JOIN bad "\n  " msg)
  message(FATAL_ERROR "UI rule broken (see UI.md):\n  ${msg}")
endif()
