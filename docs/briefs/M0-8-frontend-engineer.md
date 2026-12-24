# M0-8 Rename the app from Thesis Arena to Agentum

Goal: no screen, page title or API title still says "Thesis Arena".

Files you may change:
- ai_investment_platform/app/layout.tsx
- ai_investment_platform/components/Sidebar.tsx
- backend/main.py: only the FastAPI `title`
- README.md: only the product name in headings or text that describes the app. If it does not name the app, set the main heading to Agentum and leave the rest

Do not rename folders, database tables, Docker images, package names or the repo. Search the whole repo for "Thesis Arena" without regard to case, and list any other place you find it instead of changing it. CLAUDE.md, docs/SPEC.md and docs/TASKS.md mention the old name on purpose.

"Generate Thesis" and other uses of the word thesis are features, not the app name. Leave them alone, since the Selenium tests look for that text. If the sidebar has a logo letter or short name based on the old name, update it to match.

node_modules is already installed. .env.local holds placeholder values, not real keys, so the build needs no network access to Supabase.

Acceptance checks:
- A search of ai_investment_platform/ (without node_modules and .next) and backend/ finds no "Thesis Arena"
- `npm run lint` and `npm run build` pass. Run them inside ai_investment_platform/

Reply with the files changed, the real command output, and what Hamza should look at on screen.
