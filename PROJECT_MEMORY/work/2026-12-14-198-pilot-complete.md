# 198 · Supervised Android store pilot complete · 14 December 2026

Part 1 of 8 closed at supervised pilot scope. Session 3 covered four Vivo cases.

1. [Interrupted setup](2026-12-14-193-abandon.md) completed late and the host confirmed logout and revocation.
2. [Delayed response after expiry](2026-12-14-194-expiry.md) left Men locked.
3. [Two failed retries](2026-12-14-197-retry.md) followed by recovery. At 168 seconds active and catalogue both returned 200. The owner saw Men enabled.
4. At 172 seconds a separate owner transaction committed device revocation before the fitting returned 401. The owner saw Sign in and Men locked on Shirt. The temporary backend exercised revocation directly. Windows controls remain unverified.

Evidence from local sanitized trial traces in tmp/fv189 and owner observations. One Vivo, one real Supabase test login, temporary database and synthetic catalogue. [Host restart](2026-12-14-196-restart-trial.md) used the approved pilot identity. Connector project visibility was limited. No production deployment or permanent role change. No code changes or new Claude run for these checks.

Host exited cleanly, USB mapping removed, no listener on 8843, temporary key folders or test database PID markers found after shutdown. Offline walkthrough remains available. A future live USB pilot needs a matching host and build.

Seven delivery streams remain. Codex next reviews existing measurement evidence and reference measurements for Part 2 before any sizing decision. Keep automatic sizing off.

## TUMHARA KAAM

USB can be disconnected. No more phone actions for Part 1.
