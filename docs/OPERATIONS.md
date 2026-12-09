# Press and witness sessions

Register the available loading profiles before previewing orders. You can request several previews for the same study while the press is waiting to issue its physical edition. Save the reply's `printed` object when the specimen leaves the press. The press will use the same saved object for later reads and issue retries. Use `import_edition` after a restart when another operator is still working from that edition.

Enter each later run in its own inspection. Use `history` to read the actual late samples and the associated receipt. Save the object in the `archive` reply to transfer the complete receiving session, then open a fresh receiver and pass that object to `restore`. The saved decisions remain available by their inspection IDs.
