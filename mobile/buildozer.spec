[app]
# FioriGo 移动端（Android 优先，iOS 仅预留）。
# 构建前请把仓库根 shared/ 复制到本目录：buildozer 只打包 source.dir（即本目录）。
title = FioriGo
package.name = fiorigo
package.domain = com.fiorigo.app
source.dir = .
source.include_exts = py,png,jpg,kv,json,ico
source.exclude_dirs = __pycache__,build,bin,.buildozer
version = 0.1.14
requirements = python3,kivy
orientation = portrait
fullscreen = 0
android.permissions = INTERNET
ios.bundle_identifier = com.fiorigo.app

[buildozer]
log_level = 2
warn_on_root = 1
