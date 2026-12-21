# Register a family test device

This process is for the maintainer. Customers do not need a developer account. Google’s [free limited distribution program](https://developer.android.com/developer-verification/guides/limited-distribution) covers up to 50 individually authorized devices. It does not verify unrestricted public downloads or suppress Play Protect prompts.

1. Open [Google Account security](https://myaccount.google.com/security) and turn on **2-Step Verification** if needed. Keep backup codes private.
2. Sign in to [Android Developer Console](https://android.google.com/developerconsole). Choose **Limited distribution**. If you see a registration fee, stop and check the account type. Complete the contact details, link a payments profile with your own legal name and address, and review Google's terms.
3. Choose **Package names → Register package name** and enter `local.momtv.remote`. If it already appears, open that entry. Select the existing key or choose **Add key**. Use the SHA-256 certificate fingerprint below. The checksum of the downloaded APK is a different value.
4. If the console requests proof, save its snippet exactly as `adi-registration.properties` in Downloads. In Notepad, choose **All files** so Windows does not add .txt. Keep this file private.
5. In PowerShell 7 on the signing laptop, run the command below from the Aethora repository. Upload only the resulting ownership proof APK to Google’s matching prompt. Never upload a keystore, password or recovery file. Do not install or distribute this APK.
6. Repeat for the legacy key if offered, using the matching challenge. Change `-Track current` to `-Track legacy`. Check the registration status for each certificate in the console.
7. Use Google’s device invitation link or QR code on the family test phone. This is separate from pairing inside Aethora. Leave existing installations and their app data in place.

### Current certificate for v2.0.0 and beta.1

```text
cd1af9d7d0bf3dbd6946347c0ec1d6a856ec0c21a75a4e60a74a4d808f58faff
```

### Legacy certificate for v1.6 through v1.11

```text
0339bd481b0cf0552c0ddf476eb1e05b4e4b459a05a88f4a21e8bdb722e9d74f
```

### Private ownership proof

```powershell
./scripts/build_android.ps1 -Track current -RegistrationFile "$HOME\Downloads\adi-registration.properties"
```

The build verifies the package name, certificate and Android v2/v3 signatures. The proof stays under the ignored build directory. Normal builds use a fresh asset directory and omit this file. [Google's guidance on package registration](https://developer.android.com/developer-verification/guides/android-developer-console) explains the challenge.
