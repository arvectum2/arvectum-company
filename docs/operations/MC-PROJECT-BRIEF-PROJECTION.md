# Partial project brief count projection

The pure helper accepts an explicit current identity registry, already supplied
in-memory observations and independently supplied aggregate counts. It does not
discover files, parse task text, read the registry or authenticate source pins.
Unknown values remain null; zero means an explicit observed count only.
Aggregate columns sum only observed counts and remain null if every input is unknown.
Checked markers, open markers, duplicate-ID unknowns and unparsed rows are
distinct source diagnostics, not evidence of task completion or acceptance.
Historical cards remain in their separate original record and are not accepted
as current rows. No priorities, business state, queue, permissions or execution
are inferred. Fixtures are entirely fictitious.
