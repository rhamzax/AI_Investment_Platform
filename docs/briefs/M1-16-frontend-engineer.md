# M1-16: say when the AI is busy

On `/new?run=`, a failed run whose `error` is exactly "The AI service is busy right now. Your idea was not used up, try again in a few minutes." is an outage, not a bad idea. For it: the title is "The AI is busy", the page shows that sentence, no "What went wrong" box and no "Try" tips, and a primary button "Try again" that sends the same idea again (reuse the code in `IdeaForm`; do not copy it) and a secondary "Edit my idea". "Edit my idea", here and in the other failed states of `/new`, must open the form with the idea already filled in, not empty. Pass it without putting user text in the address.

Run `npm run lint` and the build. Answer under 80 words with the real output.
