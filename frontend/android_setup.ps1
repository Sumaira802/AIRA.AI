# Run ONCE in the frontend folder, to make the Android version of the app:
#     powershell -ExecutionPolicy Bypass -File .\android_setup.ps1
# It adds the android folder (flutter create keeps your lib folder and pubspec.yaml) and allows the app to use
# the network and to talk to your laptop over http on the Wi-Fi.
flutter create --platforms=android .
$manifest = "android\app\src\main\AndroidManifest.xml"
$xml = Get-Content $manifest -Raw
if ($xml -notmatch 'android.permission.INTERNET') {
    $xml = $xml -replace '(<manifest[^>]*>)', "`$1`n    <uses-permission android:name=`"android.permission.INTERNET`"/>"
}
if ($xml -notmatch 'usesCleartextTraffic') {
    $xml = $xml -replace '<application', '<application android:usesCleartextTraffic="true"'
}
Set-Content $manifest $xml -Encoding UTF8
Write-Host "Done. Now:  flutter build apk --release   (the file is in build\app\outputs\flutter-apk\app-release.apk)"
