# Privacy & Uganda data-protection checklist
*Developer: Koayloay Nhial Phala. This is a technical checklist, **not legal advice**.*

The site is built around the principles of Uganda's **Data Protection and Privacy Act, 2019**: consent, purpose limitation, data minimisation, security, and data-subject rights. The Privacy Policy, Terms, Cookie Policy, Media & Photography Policy and Contact/Data-Protection pages are **starter texts** that you must review (ideally with a Ugandan lawyer) and edit in Admin → Legal & info pages.

## What personal data is collected
| Data | Where | Consent | Retention suggestion |
|---|---|---|---|
| Subscriber e-mail, optional name, topics | newsletter form | checkbox, consent text + time stored | until unsubscribe |
| Feedback name/e-mail/message | contact form | checkbox | review & delete once handled |
| Event registrations | event form | checkbox | delete after the event is reported |
| Admin accounts | staff only | — | while in role |
| Hashed IP (spam/security logs) | all forms/logins | legitimate security interest | 90 days (clean periodically) |
| Analytics | none personal | — | — |

## Built-in tooling
Consent checkboxes (unticked by default); one-click unsubscribe link; admin can permanently delete a subscriber or feedback item (right to erasure); CSV export (access/portability); no IPs, no tracking cookies; GA4 only after opt-in; access restricted to Administrators; activity logging; encrypted transport when deployed on HTTPS.

## Actions for the Association
1. Appoint a person responsible for data protection and list their contact on the *Contact and Data Protection* page.
2. Check whether the Association must **register with the Personal Data Protection Office (PDPO/NITA-U)** and do so if required.
3. Have the legal pages reviewed and approved by leadership.
4. Put up photography notices at events and honour take-down requests promptly.
5. Keep backups encrypted/access-controlled; delete old data as per the table above.
6. Write a short breach-response plan (who to tell, how fast).
7. If you start sending newsletters from a tool (Mailchimp, Brevo…), add it to the Privacy Policy as a processor.
