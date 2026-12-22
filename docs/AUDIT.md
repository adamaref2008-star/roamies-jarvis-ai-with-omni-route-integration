# Mark LVIII Ultron — Phase 1 audit

Scope: the repository as it stands, checked in a Linux container. **Nothing here has been verified
on the owner's Windows PC, webcam, microphone or iPhone.**

Update after the audit: installers for Windows, macOS and Linux now install and pass the smoke tests on
GitHub's machines, and a native SwiftUI iPhone app builds there. Neither has been run on real hardware. "Exists" means the code is present, not
that it was tried on real hardware.

## Checks run
`python tests/smoke.py`: all files compile; every Holo Lab experience survives random hand input;
31 plugins load with none rejected; package installs wait for confirmation; the phone server refuses
strangers and throttles guessing. The provider tests pass (99). The window-control tests are
Windows-only and were skipped. A key-pattern scan of the whole git history found no API keys.

## Against the brief

| Area | Exists (reuse) | Missing or weak |
|---|---|---|
| Desktop assistant | Voice and text chat, computer control, file and web tools, memory, confirmations, emergency stop | Navigation is not the eight-section layout; no single Home |
| Intelligence | Cloud providers and router, Ollama manager with GPU detection, missions (Delegate), Navigator, Council | Mission dependencies and priorities need checking; one memory across every surface is unverified |
| Game Pilot | Detect, research, profiles, watch/assist/autopilot | Untested in real games |
| iPhone | Hive web app: pairing, remote screen and input, chat, missions, approvals, stop, push via ntfy | Native SwiftUI app now in `ios/` (with HoloLab controls), untested on a phone; no relay (away-from-home uses Tailscale) |
| HoloLab | 36 experiences, shared 2D physics world, powers, elements, music, space, games | No depth/3D rigid bodies, soft bodies, sculpting, engineering assembly, motors/pistons, 3D sequencer; no settings panels or quality presets |
| Live Integration | ZIP inspection, path checks, protected files, backup and rollback | No isolated execution of new code beyond load checks |
| Release | GitHub updater with staged install and rollback, launcher, crash guard | Installers now exist (unsigned); no stable-release switch |

## Security findings

Fixed in this pass:
1. The app ran `pip install` on package names chosen by the AI model without asking. It now asks for
   on-screen confirmation and refuses anything that is not a plain package name.
2. The QR sign-in address had no limit on wrong guesses. It now shares the login throttle.
3. Opening VS Code went through a shell. It no longer does.
4. Firewall setup on Linux used an undefined variable and would have crashed (Windows was unaffected).

Open (need a decision or a later phase):
- The phone server uses **plain HTTP by default**. On a shared Wi-Fi others could read the traffic.
  Use Tailscale, or switch HTTPS on.
- Paired phones **never expire** until revoked.
- The Windows firewall rule allows the whole Python interpreter to receive connections, not just the
  dashboard ports.
- Updates are **not signed**: whoever controls the GitHub account controls what the PC installs. Turn on
  two-factor authentication for that account.
- Generated code (dev agent, Forge, The Engineer) runs as your user, not in a sandbox.

## Constraints
- **Native iPhone app:** it must be built with Xcode (a Mac, or a macOS CI runner). TestFlight,
  the App Store and Apple push need the paid Apple Developer Program (about US$99 a year). Without
  it, an app installed from a Mac stops opening after 7 days.
- **PC:** an i7-8550U is a low-power laptop chip. Run one small local model at a time and use cloud
  models for heavy work. The GPU model still has to be read on the PC (`nvidia-smi`).
- **Anti-cheat games:** Game Pilot cannot be promised to work, and should not be used where banned.

## Plan
1. **Stabilise (now):** tests in the repository, security fixes, then fix what fails on the real PC.
2. **One desktop shell:** Home plus clear sections over the existing features.
3. **Phone:** keep the web app and test the native app on a real iPhone.
4. **HoloLab:** graphics quality setting, then engineering assembly. Designs stay original.
5. **Release:** code signing, stable-release switch (no self-changes without approval),
   guides, then freeze.
