# Montréal maker resources

Read [contract.cue](contract.cue) and [sources.cue](sources.cue) first. This leaf
covers in-person Montréal makerspaces, hackerspaces, public fabrication labs,
shared and tool-lending workshops, and community repair. Prefer public drop-ins,
tours, repair and hands-on technical workshops. Record membership options and
paid classes without treating them as public drop-ins.

1. Check the seed sources in French and English as available. Discover other
   providers with the contract's search terms. Search results, aggregators and
   social reposts are leads. Admit claims only from an organizer, the city or
   registration pages linked by an authoritative source. Conflicting primary
   sources remain unresolved unless an explicit dated update supersedes one.
2. Capture the specific instance in Montréal local time with an explicit date
   and confirmed venue. Normalize instants to UTC epoch seconds. Verify the
   local year, date and timezone even when a feed says “today” or repeats a
   general schedule. Do not expand recurring hours into dated events without
   confirmation. Record the official registration link, deadline, fees,
   prerequisites, tool access, language and accessibility where published.
3. Prefer a stable organizer instance ID and reconcile aliases against the
   baseline. Otherwise allocate and persist an ID after matching by organizer,
   activity, dated instance and venue. A reschedule keeps the original ID.
   Treat a market, a workshop tour and a hackathon as separate occurrences even
   if a single announcement mentions more than one. Never turn an unavailable
   page or a missing listing into a cancellation.
4. Compare with the last usable baseline. Hash a deterministic serialization
   of the normalized actionable facts (date and time, venue, availability,
   admission, registration details, fees, prerequisites, equipment, language,
   accessibility). Exclude evidence URLs, crawl timestamps and editorial
   rewrites. Keep previously verified entries for sources with coverage gaps.
   Load the exact seed roster into each run's coverage record. Mark coverage
   partial or blocked if a relevant listing was unavailable or contradictory.
5. Present changes with an official link and local time. Put imminent starts
   and registration deadlines first. Show dated tours separately from general
   membership access. Reports may include coverage gaps alongside confirmed
   changes. A no-change comparison is silent on scheduled delivery, but manual
   requests still get an answer. An initial complete baseline is for manual
   review. No booking, calendar write, or subscription is part of this leaf.

The daily cadence and 21-day horizon are contract recommendations. This leaf
does not register a runner or claim a hosted schedule, Space or completed run.

Project the source roster with `cue export ./monitoring/montreal-maker-resources -e watch`.
