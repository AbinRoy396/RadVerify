# Frontend integration report

The read-only design reference is GitHub main commit 1c6f1e6f4c2aeb25778131f29fa088f73d811090, inspected alongside the local 1e51f01 baseline. The served interface retains RAVEN branding, layout, palette, dashboard, navigation, cards and responsive styling. Manrope and Lexend are served locally with their upstream OFL notices. The existing offline symbol fallback provides icons without a CDN.

The frontend calls the maintained root api_server.py on the same origin. The user supplies a local key held in tab memory. Nothing is embedded in the frontend asset or saved in browser storage. Progress uses job polling. Case history contains transient session jobs and authorized retained cases, with confirmed deletion. Prior archive records lack active job exports. Clinical review controls unsupported by the service are disabled.

The Playwright script uses a new isolated case database and public HC18 frame with synthetic text. It captures the reference dashboard, integrated dashboard, analysis, verification evidence and mobile navigation under output/radverify-release/frontend-2.0.1. The browser export records the actual research classifier device and OOD state. No remote calls, key values or study identifiers from existing histories are needed.

- https://github.com/AbinRoy396/RadVerify/tree/1c6f1e6f4c2aeb25778131f29fa088f73d811090/frontend
