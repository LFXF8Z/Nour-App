[app]
title = Nour
package.name = nour
package.domain = org.nour
source.dir = .
source.include_exts = py,png,ttf,mp3,ogg,wav,json,txt
source.exclude_dirs = __pycache__,bin,.buildozer
version = 4.1
p4a.branch = v2024.01.21

requirements = python3,kivy==2.3.0,openssl,certifi,arabic-reshaper==3.0.0,python-bidi==0.4.2

orientation = portrait
fullscreen = 0
android.permissions = INTERNET
android.api = 33
android.minapi = 21
android.archs = arm64-v8a, armeabi-v7a
android.accept_sdk_license = True
android.allow_backup = True

[buildozer]
log_level = 2
warn_on_root = 1
