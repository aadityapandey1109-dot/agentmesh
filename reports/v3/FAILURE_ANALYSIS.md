# Failure analysis

| Observation | Root cause | Resolution |
| --- | --- | --- |
| Initial handoff/plan/delivery test expected a review result but received a 404 payload | The API fixture replaced the store but retained the module's default Integration service, which held another database. | Bind the fixture Integration service to the disposable store. Production startup creates both with the same store. The workflow assertions remain unchanged. |
| Browser-backed project verification initially assumed Playwright was unavailable | The historical test asserted an unconditional skipped browser result. | Keep the independent project test assertion. Require a Chromium pass when the explicit browser suite is enabled. The preview now verifies the browser HTTP response and reports a missing browser as unavailable. |
| Initial Ollama CLI inventory under restricted execution could not connect to localhost | The default execution sandbox blocks local socket access. | Ran the authorized localhost command and live integration separately. The installed qwen2.5:3b model produced a real checkpoint in a disposable project. |
