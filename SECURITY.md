# Security policy

## Supported scope

Report issues against the current `main` branch. Versioned synthetic captures remain historical evidence; changing their contents is not a security patch. This lab is not approved for production incident response or real customer data.

The public viewer is a static replay of synthetic records. Local investigation and remediation code has different permissions and costs; a green replay does not demonstrate a secure live deployment. See [V3 controls](docs/v3-controls.md), [evaluation limits](docs/evaluation.md), and [cost controls](docs/cost-controls.md).

## Report a vulnerability privately

Email **erdal@eai.engineering** with a concise description, affected commit, reproducible steps using synthetic data, expected boundary and observed behavior. Do not put an API key, access token, personal data or an exploitable credential into a public issue. A GitHub private vulnerability report may also be used when that option is available on the repository.

Examples worth reporting include escaping an experiment scope, bypassing an operator approval, executing a mutation from the recorded viewer, exposing credentials or bypassing the local cost reservation boundary. Explain which environment was tested. The local budget ledger is not an account-wide billing control.

Use only systems and synthetic data you are authorized to test. Please allow time to investigate before publishing operational exploit details. No response-time guarantee or bounty program is implied.
