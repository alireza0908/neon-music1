
[app]
title = NEON MUSIC
package.name = neonmusic
package.domain = org.alireza0809

source.dir = .
source.include_exts = py,png,jpg,jpeg,kv,atlas

version = 1.0
requirements = python3,kivy,pyjnius,arabic-reshaper

orientation = portrait
fullscreen = 0

android.permissions = READ_EXTERNAL_STORAGE,WRITE_EXTERNAL_STORAGE
android.api = 33
android.minapi = 23
android.ndk = 25b
android.archs = armeabi-v7a
android.build_tools_version = 35.0.0
android.accept_sdk_license = True
android.skip_update = True
android.allow_backup = False

[buildozer]
log_level = 2
warn_on_root = 1
