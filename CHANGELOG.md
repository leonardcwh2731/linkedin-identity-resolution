# Changelog

Dated notes on what changed and why. Lessons come from running this in production; people
and clients are not named.

## 2026-11-17: Tenure gate
An address last used in early 2024 matched a person who joined that company in late 2025.
Name and company both checked out. Added the tenure gate: reject only when every role at the
company falls outside the address's real usage window and the profile shows another employer
at that time.

## 2026-11-13: Header names as a second layer
The display name on the email header ("First Last <address>") now feeds both the search query
and the name gate. A nameless address like `ab@` can now be confirmed when the header carries
a matching full name.

## 2026-09-19: Name gate before substituting a profile
A re-run proposed replacing a contact's stored profile with the company's co-founder, who
shared the contact's first name. Both verified on the company check. Added `names_agree`:
the surname is the last token by position. An early version read the longest token and got
compound names backwards.

## 2026-09-19: Same person means same member id
One profile can live under several URLs. Comparing slugs would have re-created hundreds of
rows for no gain. The same-person test now uses the stable member id or username, and an
alias is refreshed in place.

## 2026-09-19: Safe re-key order
An earlier swap helper copied an allow-list of fields and silently dropped do-not-contact.
It also deleted before repointing, which fails on the foreign key from the suggestion log.
Re-key now copies the whole row, asserts protected fields, repoints children, and deletes
last.

## 2026-08-27: Contact mining
Some real relationships have no findable profile, and those addresses were dropped. Added a
fallback that reads the correspondence and imports a contact only with full name, job title
and company, each quoted from real mail. Titles turned out to appear in mail only about 33%
of the time, which is the main limit on recall.

## 2026-06-10: Verification moved into the waterfall
Discovery used to keep the first URL any source returned and verify later. A wrong early hit
then blocked a right later one. Each stage's candidates (FindyMail reverse lookup, then
Google search, then post author) are now verified on the spot and an unverified stage falls
through.
