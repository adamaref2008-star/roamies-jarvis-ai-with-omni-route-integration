# Ultron for iPhone

A native SwiftUI app for the same Ultron on your PC: home, chat with voice, remote screen and input,
HoloLab controls, missions, settings and emergency stop. It needs iOS 16 or later, and Ultron
running on the PC.

## Pair it
On the PC press **Remote Control**. In the app, scan the code, or type the PC's address and the key.
Away from home, use the PC's Tailscale address.

## Get it onto your iPhone
Apple only runs apps that are signed. Pick one:

| Route | Needs | How long it lasts |
|---|---|---|
| Sideload the unsigned IPA from GitHub (Sideloadly or AltStore, on Windows) | A free Apple ID | 7 days, then re-install |
| Xcode on a Mac: `brew install xcodegen && cd ios && xcodegen && open Ultron.xcodeproj` | A Mac and a free Apple ID | 7 days |
| TestFlight or App Store | Apple Developer Program (about US$99 a year) | TestFlight builds 90 days |

The IPA: on GitHub open **Actions → iPhone app →** the newest green run **→ Ultron-unsigned-ipa**.

For TestFlight: join the Developer Program, set your team in Xcode (Signing & Capabilities),
Product → Archive, then Distribute App → App Store Connect, and add yourself as a tester.

## Limits
Notifications come through the free **ntfy** app (Settings → Set up notifications). Apple push needs
the paid programme. The app updates only while it is open.
