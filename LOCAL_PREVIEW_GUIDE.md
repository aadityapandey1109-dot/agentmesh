# Local previews and verification

Choose a project and select **Run Project**. The project delivery panel shows the actual localhost URL. **Open Preview** uses the default browser, while **Open in Edge** launches Microsoft Edge when installed. Use **Stop Preview**, **Restart Preview** and **Preview Logs** to manage the session.

Static projects use the root index.html. Vite projects use the existing dev or preview script and detect the package manager from the lockfile. Install the project's dependencies before starting Vite. AgentMesh selects an available local port and waits for an HTTP response before reporting the preview as running.

**Test Project** runs available JavaScript build and test scripts or Python syntax checks and configured pytest tests. Static checks verify the entry point and local assets. The result separates build, tests, HTTP and browser verification. Browser automation runs when the Python Playwright package and its Chromium browser are available. Otherwise it is reported as not run.

Previews bind to 127.0.0.1. A normal coordinator shutdown stops its previews. After an abrupt shutdown, inspect any remaining development-server processes before restarting a preview. Preview status is not recovered by trusting an old process ID.
