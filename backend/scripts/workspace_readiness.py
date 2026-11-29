#!/usr/bin/env python3
"""
Kilo Improvement #1 (021-R18): Workspace-Specific React Readiness Detection

Provides deterministic detection of when each workspace component has fully
mounted and rendered its functional content, replacing arbitrary screenshot delays.

Each workspace has unique DOM markers that indicate ready state:
- ConsentManagerWorkspace: consent records table + form + tabs
- CampaignBuilderWorkspace: campaigns table + new campaign form + tabs  
- SchedulerDashboardWorkspace: jobs table + create job form + tabs
- FollowUpDesignerWorkspace: follow-up templates table + form + tabs
- CallSimulatorWorkspace: call simulator controls + status display

Usage:
    from scripts.workspace_readiness import wait_for_workspace_ready
    await wait_for_workspace_ready(page, "consent")  # waits for consent workspace
"""

from __future__ import annotations

import asyncio
from typing import Literal

WorkspaceType = Literal[
    "consent",
    "campaigns", 
    "scheduler",
    "followup",
    "telephony",
    "lead-hunter",
    "crm",
    "call-history",
    "human-escalation",
    "voice-sales",
    "sales-expert",
    "customer-discovery",
    "solution-matching",
    "conversation-intelligence",
    "objection-handling",
    "negotiation-intelligence",
    "proposal-intelligence",
    "customer-memory",
    "sales-progression",
    "product-intelligence",
]

# Workspace-specific readiness selectors
# Each selector targets a unique element that only exists when the workspace
# has fully mounted and rendered its functional content
WORKSPACE_READINESS_SELECTORS: dict[WorkspaceType, list[str]] = {
    "consent": [
        ".workspace.consent-manager",  # Root workspace container
        ".workspace-tabs button:has-text('Consent Records')",  # Tab navigation
        "form.form-panel",  # Create consent record form
        "table.data-table",  # Records table
    ],
    "campaigns": [
        ".workspace.campaign-builder",  # Root workspace container
        ".workspace-tabs button:has-text('Campaigns')",  # Tab navigation
        "form.form-panel",  # Campaign form
        "table.data-table",  # Campaigns table
    ],
    "scheduler": [
        ".workspace.scheduler-dashboard",  # Root workspace container
        ".workspace-tabs button:has-text('Job Queue')",  # Tab navigation
        "form.form-panel",  # Job creation form
        "table.data-table",  # Jobs table
    ],
    "followup": [
        ".workspace.followup-designer",  # Root workspace container
        ".workspace-tabs button:has-text('Templates')",  # Tab navigation
        "form.form-panel",  # Template form
        "table.data-table",  # Templates table
    ],
    "telephony": [
        ".workspace.call-simulator",  # Root workspace container
        ".workspace-tabs button:has-text('Calls')",  # Tab navigation
        "form.form-panel",  # Call form
        "table.data-table",  # Calls table
    ],
    "lead-hunter": [
        "button:has-text('Overview')",  # Tab navigation
        "[role='tab']",  # Tab list
    ],
    "crm": [
        "h2:has-text('CRM')",
        "table",  # Prospect companies table
        "input[placeholder*='search' i]",  # Search input
    ],
    "call-history": [
        "h2:has-text('Call History')",
        "table",  # Call records table
    ],
    "human-escalation": [
        "h2:has-text('Human Escalation')",
    ],
    "voice-sales": [
        ".workspace:has-text('Voice Sales Expert')",
        "button:has-text('Start Listening')",  # Voice control
        ".transcript-display",
    ],
    "sales-expert": [
        "h2:has-text('Sales Expert')",
        ".workspace-tabs",
        "table.data-table",
    ],
    "customer-discovery": [
        "h2:has-text('Customer Discovery')",
        "form.form-panel",
        "table.data-table",
    ],
    "solution-matching": [
        "h2:has-text('Solution Matching')",
        "button:has-text('Run Matching')",
        "table.data-table",
    ],
    "conversation-intelligence": [
        "h2:has-text('Conversation Intelligence')",
        "button:has-text('Create Session')",
        "table.data-table",
    ],
    "objection-handling": [
        "h2:has-text('Objection Handling')",
        "form.form-panel",
        "table.data-table",
    ],
    "negotiation-intelligence": [
        "h2:has-text('Negotiation Intelligence')",
        "form.form-panel",
        "table.data-table",
    ],
    "proposal-intelligence": [
        "h2:has-text('Proposal Intelligence')",
        "form.form-panel",
        "table.data-table",
    ],
    "customer-memory": [
        "h2:has-text('Customer Memory')",
        "button:has-text('Create Memory')",
        "table.data-table",
    ],
    "sales-progression": [
        "h2:has-text('Sales Progression')",
        "table.data-table",
        "button:has-text('Transition')",
    ],
    "product-intelligence": [
        "h2:has-text('Product Intelligence')",
        "form.form-panel",
        "table.data-table",
    ],
}


async def wait_for_workspace_ready(
    page,
    workspace: WorkspaceType,
    timeout: int = 10000,
    poll_interval: int = 200,
) -> bool:
    """
    Wait for a specific workspace to be fully rendered and interactive.
    
    Args:
        page: Playwright page object (async API)
        workspace: The workspace type to wait for
        timeout: Maximum time to wait in milliseconds
        poll_interval: Polling interval in milliseconds
        
    Returns:
        True if workspace is ready, False if timeout exceeded
    """
    selectors = WORKSPACE_READINESS_SELECTORS.get(workspace, [])
    if not selectors:
        # No specific selectors defined - fall back to basic mount check
        try:
            await page.wait_for_selector(f"[data-workspace='{workspace}']", timeout=timeout)
            return True
        except Exception:
            return False

    # First wait for network to be idle (page loaded)
    try:
        await page.wait_for_load_state("networkidle", timeout=5000)
    except Exception:
        pass

    start_time = asyncio.get_event_loop().time() * 1000
    
    while True:
        try:
            # Check all required selectors are present and visible
            all_ready = True
            for selector in selectors:
                try:
                    element = await page.wait_for_selector(selector, timeout=poll_interval)
                    if not element or not await element.is_visible():
                        all_ready = False
                        break
                except Exception:
                    all_ready = False
                    break
            
            if all_ready:
                return True
                
        except Exception:
            pass
        
        elapsed = asyncio.get_event_loop().time() * 1000 - start_time
        if elapsed >= timeout:
            return False
            
        await asyncio.sleep(poll_interval / 1000)
    
    return False


def get_workspace_ready_indicators(workspace: WorkspaceType) -> list[str]:
    """Get the CSS selectors that indicate a workspace is ready."""
    return WORKSPACE_READINESS_SELECTORS.get(workspace, [])


def validate_workspace_ready(page, workspace: WorkspaceType) -> dict:
    """
    Validate workspace readiness and return detailed status.
    Useful for debugging and evidence collection.
    """
    selectors = WORKSPACE_READINESS_SELECTORS.get(workspace, [])
    results = {}
    
    for selector in selectors:
        try:
            element = page.query_selector(selector)
            # query_selector is synchronous in sync API, async in async API
            # We need to handle both - check if it's a coroutine
            import inspect
            if inspect.iscoroutine(element):
                # This is async API - can't use sync validate here
                results[selector] = {"found": False, "visible": False, "error": "async context required"}
            else:
                results[selector] = {
                    "found": element is not None,
                    "visible": element.is_visible() if element else False,
                }
        except Exception as e:
            results[selector] = {"found": False, "visible": False, "error": str(e)}
    
    all_ready = all(r.get("found", False) and r.get("visible", False) for r in results.values())
    return {
        "workspace": workspace,
        "ready": all_ready,
        "selectors_checked": len(selectors),
        "selectors_passed": sum(1 for r in results.values() if r.get("found") and r.get("visible")),
        "details": results,
    }


async def wait_for_any_workspace_ready(page, timeout: int = 10000) -> WorkspaceType | None:
    """Wait for any known workspace to become ready, return the workspace type."""
    for workspace in WORKSPACE_READINESS_SELECTORS:
        if await wait_for_workspace_ready(page, workspace, timeout=timeout):
            return workspace
    return None


if __name__ == "__main__":
    import sys
    import asyncio
    
    # Simple validation that the module loads correctly
    print("Workspace Readiness Detection Module")
    print("=" * 50)
    print(f"Defined workspaces: {len(WORKSPACE_READINESS_SELECTORS)}")
    for ws, selectors in WORKSPACE_READINESS_SELECTORS.items():
        print(f"  {ws}: {len(selectors)} readiness selectors")
    print("\nModule loaded successfully.")
    sys.exit(0)