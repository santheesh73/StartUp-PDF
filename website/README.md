# Startup-PDF Website & Web Workspace

Next.js 14+ App Router web application and browser-based PDF workspace foundation.

## Architectural Boundaries

- **Separation of Concerns:** Pure browser and server components. Operates independently from the mobile application.
- **Contract Driven:** Submissions and schemas adhere directly to OpenAPI specifications defined in `contracts/openapi.yaml`.
- **Honest Status:** Features are presented with their genuine implementation status.
- **Security:** Strict TypeScript configuration, Zod input validation, zero hidden document tracking.

## Directory Structure

```text
website/
├── app/                     # Next.js App Router routes
│   ├── layout.tsx           # Global responsive layout
│   ├── page.tsx             # Landing hero and architecture pillars
│   ├── features/            # Inventory of 33 planned tools
│   ├── workspace/           # Interactive PDF processing workspace
│   ├── privacy/             # Transparent data confidentiality policy
│   ├── faq/                 # Architecture and project questions
│   ├── download/            # Mobile distribution instructions
│   └── contact/             # Developer contact & feedback
├── components/              # UI components (Button, Card, Navbar, Footer)
├── lib/
│   ├── schemas/             # Zod contract schemas (JobRequest, JobResponse)
│   └── utilities/           # Tailwind class merger
├── tests/                   # Vitest unit and contract tests
├── package.json             # Node.js dependencies
└── tsconfig.json            # Strict TypeScript configuration
```

## Setup & Verification

```bash
# 1. Install dependencies
npm install

# 2. Run TypeScript type checks
npm run typecheck

# 3. Run ESLint
npm run lint

# 4. Run tests
npm test

# 5. Build production bundle
npm run build

# 6. Start development server
npm run dev
```
