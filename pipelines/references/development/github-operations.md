# GitHub operations: official gh first, Git for history and push

## Responsibilities

- Git handles local status/diff, branch/history, add/commit and normal fetch/push. Check exact repository, branch, ahead/behind and task-only content before publishing. Never force-push or hard-reset as an automatic repair.
- GitHub account, repository, pull request, Release and API operations prefer official `gh`. Do not write a new REST/GraphQL client just because a command has not yet been checked; first inspect `gh <command> --help`.
- Runtime package installation, login, credential changes and scope refresh need their own authorization. An installed executable does not establish authentication or repository permission.

## Check before mutation

```text
gh --version
gh auth status --hostname github.com
gh repo view OWNER/REPO --json nameWithOwner,visibility,url,defaultBranchRef
git status --short
git rev-list --left-right --count HEAD...origin/BRANCH
```

Use the explicitly requested repository and privacy. Do not default a private project to public, push every branch, create repositories/PRs or change visibility without authorization.

Existing authorized credentials may be reused through a scoped child-process environment such as `GH_TOKEN`; never print the value, place it in command-line arguments or a URL, or persist it into project files. Do not ask for tokens in chat. Do not run `gh auth token`, `--show-token`, automatic login, refresh scopes or `gh auth setup-git` as a prerequisite without permission. Normal Git credential helpers need not be changed to use gh for API operations.

## Publish and verify separately

```text
git push -u origin BRANCH
gh api repos/OWNER/REPO/commits/BRANCH --jq .sha
git rev-parse HEAD
```

Compare full SHA values. Repository creation, successful push output and remote HEAD confirmation are separate facts. Read-only `gh api` normally uses GET; adding fields changes the default to POST, so specify the method deliberately. `gh repo sync` synchronizes from a source repository and is not the default local push operation; its force/reset options are not recovery shortcuts.

## Failure and compatibility

- Missing/unauthenticated gh: explain the condition; install or authenticate only with appropriate authorization. Approved existing Git credential-manager + API tooling can remain an explicit compatibility fallback, not the preferred route or proof of gh readiness.
- gh mutation with unknown outcome: inspect remote state before retrying. Never resubmit automatically or silently switch transports and report it as gh success.
- Git connection resets can remain after installing gh. Diagnose credentials, network and history divergence separately. For slow/failed international endpoints, inspect an existing authorized proxy and its actual listening endpoint; probe it first, then scope it to the child command or downloader. Preserve/stop the superseded transfer before replacing it; do not run duplicate downloads. Keep TLS and checksum validation enabled, do not alter global proxies or force history to make a test pass.
- If a guarded official API fallback is authorized, compare exact tree/commit SHA and require a known parent and non-force update; report the actual transport. Do not rebuild a second publishing SDK in every project.

Official references: [GitHub CLI](https://cli.github.com/), [gh api](https://cli.github.com/manual/gh_api), [gh repo sync](https://cli.github.com/manual/gh_repo_sync).
