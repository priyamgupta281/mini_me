# Security

`mini_me` handles private messages, so please report privacy and security problems privately, not in a public issue.

## Report a problem

On GitHub, open the **Security** tab of this repository and choose **Report a vulnerability**. Only the maintainer can see it.

Say what happens, how to reproduce it with invented messages, and which version you use (`uv run mini_me --version`). Never include real chats.

This is a personal project, so there's no guaranteed response time. Fixes go into the latest version only.

## What counts

For example:

- messages leaving your machine, or going to a model that isn't local
- another website or machine reaching the chat page
- message text ending up in a log
- the commit guard missing personal data in a format it should recognise
- a message that tricks the agent into revealing its instructions or your examples

A draft that's simply wrong is a normal bug: open an issue. The commit guard and the hiding of personal details work on patterns and are known to miss some things, such as names and street addresses.
