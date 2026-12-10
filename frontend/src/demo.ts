import type { Workspace } from './types'

const date = (day: number, hour = 14) => new Date(Date.UTC(2026, 11, day, hour)).toISOString()

export const demoWorkspace: Workspace = {
  revision: 'demo',
  projects: [
    {
      id: 'remote-brain', name: 'Remote Brain Jarvis', category: 'product', status: 'active',
      description: 'Shared project memory and handoffs for Codex and Claude.',
      nextAction: 'Connect the workspace UI to the shared API.', updatedAt: date(10),
    },
    {
      id: 'developer-docs', name: 'Developer Docs', category: 'engineering', status: 'active',
      description: 'Onboarding guides, API references, and integration examples.',
      nextAction: 'Review the API quickstart and verify its examples.', updatedAt: date(9),
    },
    {
      id: 'release-workflow', name: 'Release Workflow', category: 'operations', status: 'review',
      description: 'A repeatable release checklist for shared projects.',
      nextAction: 'Review the proposed checklist before the next release.', updatedAt: date(8),
    },
  ],
  handoffs: [
    {
      id: 'workspace-api', projectId: 'remote-brain', title: 'Connect the workspace UI',
      from: 'codex', to: 'claude', status: 'open',
      summary: 'The frontend covers projects, handoffs, proposals, and approved memory. It reads from a single workspace snapshot.',
      nextAction: 'Implement the workspace read endpoint, then the handoff and proposal mutations.',
      reference: 'docs/claude-backend-handoff.md', createdAt: date(10, 15),
    },
    {
      id: 'quickstart', projectId: 'developer-docs', title: 'Review the API quickstart',
      from: 'claude', to: 'codex', status: 'open',
      summary: 'The quickstart draft includes local setup and the first API read.',
      nextAction: 'Run the steps from a clean checkout and flag anything ambiguous.',
      reference: '', createdAt: date(9),
    },
  ],
  proposals: [
    {
      id: 'source-paths', projectId: 'remote-brain', author: 'claude', status: 'pending',
      title: 'Require a source path for shared decisions',
      summary: 'Give each decision a stable reference so both assistants can trace it to the original record.',
      change: 'Include the source file or review link with each approved decision.',
      target: 'active/decisions.md', createdAt: date(10, 14),
    },
    {
      id: 'release-check', projectId: 'release-workflow', author: 'codex', status: 'pending',
      title: 'Add a final release verification step',
      summary: 'Make the owner-facing smoke test part of the release checklist.',
      change: 'Verify the published release from a clean browser session.',
      target: 'work/release-checklist.md', createdAt: date(8),
    },
  ],
  memory: [
    {
      id: 'memory-source', projectId: 'remote-brain', title: 'GitHub is the source of truth',
      category: 'decision', path: 'active/decisions.md', updatedAt: date(10, 13),
      content: 'Both assistants read approved context from the private repository. The current main revision is the reference for shared decisions and project state.',
    },
    {
      id: 'memory-preferences', projectId: null, title: 'Working preferences',
      category: 'preference', path: 'memory/preferences.md', updatedAt: date(9),
      content: 'Lead with the outcome. Keep handoffs concise and include a concrete next action, the relevant reference, and any unresolved blocker.',
    },
    {
      id: 'memory-project', projectId: 'remote-brain', title: 'Remote Brain project brief',
      category: 'project', path: 'active/projects/remote-brain.md', updatedAt: date(8),
      content: 'Build a workspace where Codex and Claude can read the same project context and leave an auditable handoff. The owner reviews durable changes before they enter shared memory.',
    },
  ],
  activity: [
    {
      id: 'activity-handoff', actor: 'codex', description: 'Created a handoff for Claude',
      createdAt: date(10, 15), target: { kind: 'handoff', id: 'workspace-api' },
    },
    {
      id: 'activity-proposal', actor: 'claude', description: 'Submitted a memory proposal',
      createdAt: date(10, 14), target: { kind: 'proposal', id: 'source-paths' },
    },
    {
      id: 'activity-memory', actor: 'owner', description: 'Approved a workspace decision',
      createdAt: date(10, 13), target: { kind: 'memory', id: 'memory-source' },
    },
  ],
}
