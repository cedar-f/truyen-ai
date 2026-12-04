The first pass reserved a reference slot for staging. Verify the identity of $name against the attached approved sample. When that identity already matches, assess the rest of the image normally.

If the identity needs correction and you can identify that exact person and one tight face region, report the identity issue at impact 10, set repair_scope to MASK_INPAINT, include the region, and set suspect_asset_id to "$key". This is an exception to the default empty value for MASK_INPAINT. Write an English edit instruction for only that person.

If the person is absent, obscured, or cannot be identified reliably, report the identity issue at impact 10 with no box. Preserve the rest of the image for human review.
