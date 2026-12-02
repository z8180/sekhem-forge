import re, sys, pathlib, glob
root = pathlib.Path(sys.argv[1]) / 'android' / 'app'
man = root / 'src/main/AndroidManifest.xml'
m = man.read_text()
perms = '<uses-permission android:name="android.permission.INTERNET"/>\n<uses-permission android:name="android.permission.POST_NOTIFICATIONS"/>\n<uses-permission android:name="android.permission.USE_BIOMETRIC"/>\n'
queries = '<queries><intent><action android:name="android.intent.action.TTS_SERVICE"/></intent></queries>\n'
m = m.replace('<application', perms + queries + '<application', 1)
m = m.replace('<application', '<application android:allowBackup="false" android:usesCleartextTraffic="false" android:label="Music Player"', 1)
m = re.sub(r'android:label="forge"', '', m)
man.write_text(m)
for f in glob.glob(str(root / 'src/main/kotlin/**/MainActivity.kt'), recursive=True):
    pathlib.Path(f).write_text('''package com.sekhem.forge

import android.os.Bundle
import android.view.WindowManager
import io.flutter.embedding.android.FlutterFragmentActivity

class MainActivity : FlutterFragmentActivity() {
    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        window.setFlags(WindowManager.LayoutParams.FLAG_SECURE, WindowManager.LayoutParams.FLAG_SECURE)
    }
}
''')
# local_auth shows its prompt through androidx.biometric, which needs an AppCompat theme on the activity
for sf in glob.glob(str(root / 'src/main/res/values*/styles.xml')):
    st = pathlib.Path(sf).read_text()
    st2 = re.sub(r'parent="@android:style/Theme\.[A-Za-z.]*"', 'parent="Theme.AppCompat.Light.NoActionBar"', st)
    pathlib.Path(sf).write_text(st2)
    print('styles patched', sf, st != st2)
g = root / 'build.gradle'
t = g.read_text()
t = re.sub(r'minSdkVersion\s+flutter\.minSdkVersion', 'minSdkVersion 23', t)
t = t.replace('compileOptions {', 'compileOptions {\n        coreLibraryDesugaringEnabled true', 1)
t = re.sub(r'(signingConfig\s*=?\s*signingConfigs\.debug)', r'\1\n            minifyEnabled false\n            shrinkResources false', t, count=1)
t += "\ndependencies {\n    coreLibraryDesugaring 'com.android.tools:desugar_jdk_libs:2.1.4'\n}\n"
g.write_text(t)
print(t)
assert 'minifyEnabled false' in t, 'minify patch did not apply'
