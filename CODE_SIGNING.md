# Code signing policy

**RT60 Tuner 2.2 (v2.2.0) is unsigned.** The project is seeking free signing through the SignPath Foundation. There is no claim of approval or signature for the current release. The [release page](https://github.com/Howard-Starfield/Keyboard-Tunner---RT60/releases) identifies the signing status of each download.

After approval, releases signed through this program will carry the following attribution.

> Free code signing provided by [SignPath.io](https://about.signpath.io/), certificate by [SignPath Foundation](https://signpath.org/).

The Foundation would be the certificate publisher. The executable's company and product metadata identify the project and cannot establish a signature.

## Who may approve a release

| Role | Maintainer | Responsibility |
| --- | --- | --- |
| Committer and reviewer | [Howard-Starfield](https://github.com/Howard-Starfield) | Review outside contributions, dependency changes, packaging and workflows before merging. |
| Signing approver | [Howard-Starfield](https://github.com/Howard-Starfield) | Inspect the exact commit, tag, build evidence and signing request. Manually approve each release. |

This is a single-maintainer project. Signing participants must use multi-factor authentication for GitHub and SignPath. Review the [Foundation conditions](https://signpath.org/terms) before granting any new signing role.

## Eligible builds

1. The public [Windows build workflow](.github/workflows/windows.yml) tests checked-out source and packages the Windows x64 executable with pinned actions and hash-checked wheels. Pull requests run without signing credentials. They cannot submit signing requests.
2. A release must come from a reviewed commit on `main` and a matching version tag. Verify the run, commit, tag, artifact ID, product name **RT60 Tuner**, numeric and text versions, and expected filename. Reject artifacts from local uploads, pull requests, forks, failed builds or unreviewed refs.
3. Only the project's own executable is eligible. Bundled upstream libraries keep their original licenses. Do not submit them as separate binaries for signing under this project.
4. After onboarding, submit the original GitHub Actions artifact through SignPath's verified GitHub integration. Require the approved project, release signing policy and product metadata restrictions. Each request requires manual approval. Never substitute a locally rebuilt file.
5. Before publishing a signed release, verify a valid Authenticode signature, expected Foundation signer and timestamp, run the packaged offline self-test, and calculate new checksums from the signed files. Label the release accurately and link this policy and the [privacy statement](PRIVACY.md).

The current workflow stops after producing an unsigned artifact. It has no signing credentials or automatic release publisher.

## Check a download

Download from [GitHub Releases](https://github.com/Howard-Starfield/Keyboard-Tunner---RT60/releases). In PowerShell, use the actual filename of the downloaded build.

```powershell
Get-AuthenticodeSignature .\RT60-Tuner-2.2-Windows-x64.exe |
    Select-Object Status, SignerCertificate, TimeStamperCertificate
Get-FileHash .\RT60-Tuner-2.2-Windows-x64.exe -Algorithm SHA256
```

For v2.2.0, expect `NotSigned`. Compare the hash with the corresponding release checksum. A matching hash checks file integrity and does not certify the publisher. If a future release described as signed fails verification, do not run it. Report the release URL and discrepancy to the maintainer without including private files.

## Privacy

The desktop application communicates locally with the keyboard. It has no telemetry, account service or automatic network uploads. See [Privacy statement](PRIVACY.md) for device data, file locations and third-party services.
