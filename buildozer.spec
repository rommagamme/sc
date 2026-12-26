[app]

title = Game Stretch
package.name = gamestretch
package.domain = org.gamestretch

source.dir = .
source.include_exts = py,png,jpg,kv,atlas

version = 1.0.3

requirements = python3,kivy==2.3.0,pyjnius

orientation = orientation
fullscreen = 0

android.permissions = INTERNET,QUERY_ALL_PACKAGES,READ_EXTERNAL_STORAGE,MANAGE_EXTERNAL_STORAGE
p4a.branch = v2024.01.21
android.api = 33
android.minapi = 24
android.ndk = 25b
android.archs = arm64-v8a
android.allow_backup = True
android.accept_sdk_license = True

[buildozer]

log_level = 2
warn_on_root = 1
