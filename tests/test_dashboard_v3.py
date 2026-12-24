"""Browser smoke for real coordinator controls."""
import os

import pytest

from test_scheduler import mesh


@pytest.mark.skipif(os.environ.get("AGENTMESH_BROWSER_SMOKE") != "1", reason="Browser smoke is opt-in")
def test_dashboard_request_and_resource_controls(mesh, tmp_path):
    from playwright.sync_api import sync_playwright

    request, project, _, _, _ = mesh
    with sync_playwright() as playwright:
        browser = playwright.chromium.launch(executable_path=os.getenv("PLAYWRIGHT_BROWSER_PATH"))
        try:
            page = browser.new_page()
            page.goto(f"http://127.0.0.1:{request.port}/", wait_until="domcontentloaded")
            # The fixture exposes the coordinator token only to the local browser test.
            page.locator("#token").fill(request.token)
            page.locator("#connect").click()
            page.locator(f'#project option[value="{project}"]').wait_for(state="attached")
            page.locator("#project").select_option(project)
            page.get_by_role("button", name="Plan a request").click()
            page.locator("#requestGoal").fill("Build a local notes application")
            page.get_by_role("button", name="Preview tasks").click()
            page.get_by_text("Verify the full workflow", exact=True).wait_for()
            page.locator("#saveModal").click()
            page.locator("#tasks").get_by_text("Implement the user interface", exact=True).wait_for()
            page.get_by_role("button", name="Inspect project").click()
            page.locator("#modal").get_by_text("Project inspection").wait_for()
            page.locator("#modal").get_by_text("tracked files inspected", exact=False).wait_for()
            page.locator("#closeModal").click()
            page.get_by_role("button", name="Resources").click()
            page.get_by_text("Scheduled executions", exact=False).wait_for()
            page.locator("#closeModal").click()
            assert len(request(f"/api/projects/{project}/tasks")["tasks"]) == 3
            new_repo = tmp_path / "New project café"
            page.locator("#newProject").click()
            page.locator("#pname").fill("New project")
            page.locator("#proot").fill(str(new_repo))
            page.locator("#projectSetup").select_option("initialize")
            page.locator("#saveModal").click()
            page.locator("#project").get_by_role("option", name="New project").wait_for(state="attached")
            assert (new_repo / ".git" / "HEAD").read_text(encoding="ascii").strip() == "ref: refs/heads/main"
        finally:
            browser.close()
