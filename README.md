# Repository Coverage

[Full report](https://htmlpreview.github.io/?https://github.com/yauheniya-ai/docsmind/blob/python-coverage-comment-action-data/htmlcov/index.html)

| Name                                                            |    Stmts |     Miss |   Cover |   Missing |
|---------------------------------------------------------------- | -------: | -------: | ------: | --------: |
| src/docsmind/\_\_init\_\_.py                                    |       15 |        2 |     87% |     24-25 |
| src/docsmind/adapters/\_\_init\_\_.py                           |        0 |        0 |    100% |           |
| src/docsmind/adapters/blobs/\_\_init\_\_.py                     |        0 |        0 |    100% |           |
| src/docsmind/adapters/blobs/filesystem.py                       |       17 |        1 |     94% |        37 |
| src/docsmind/adapters/embeddings/\_\_init\_\_.py                |        8 |        1 |     88% |        20 |
| src/docsmind/adapters/embeddings/openai\_embeddings.py          |       49 |       38 |     22% |28-37, 40-51, 54-64, 69-79 |
| src/docsmind/adapters/llm/\_\_init\_\_.py                       |       14 |        1 |     93% |        29 |
| src/docsmind/adapters/llm/anthropic\_llm.py                     |       69 |       51 |     26% |40, 55-63, 67-101, 113-155 |
| src/docsmind/adapters/llm/openai\_llm.py                        |       95 |       73 |     23% |34-42, 56, 73-94, 106-182 |
| src/docsmind/adapters/storage/\_\_init\_\_.py                   |        0 |        0 |    100% |           |
| src/docsmind/adapters/storage/memory.py                         |      134 |       15 |     89% |30-45, 62-63, 127, 133, 184, 195-198 |
| src/docsmind/adapters/storage/postgres/\_\_init\_\_.py          |        0 |        0 |    100% |           |
| src/docsmind/adapters/storage/postgres/agent\_store.py          |       74 |       74 |      0% |     3-181 |
| src/docsmind/adapters/storage/postgres/change\_store.py         |      137 |       89 |     35% |58, 62-64, 68, 97-101, 111-113, 116-130, 134, 145-148, 173-175, 178-181, 184-196, 200, 216-230, 233-251, 254-257, 261-269, 272, 277, 282-287, 292-294, 297-302, 305-309 |
| src/docsmind/adapters/storage/postgres/engine.py                |       10 |        0 |    100% |           |
| src/docsmind/adapters/storage/postgres/repository.py            |      227 |       60 |     74% |106, 124, 153, 197-200, 213-226, 336-352, 378-383, 446, 509-529, 536-553, 681-693, 728-735, 769, 779-781, 811, 823 |
| src/docsmind/adapters/storage/postgres/tables.py                |       27 |        0 |    100% |           |
| src/docsmind/adapters/tracing/\_\_init\_\_.py                   |        0 |        0 |    100% |           |
| src/docsmind/adapters/vision/\_\_init\_\_.py                    |       13 |        1 |     92% |        31 |
| src/docsmind/adapters/vision/captioners.py                      |       55 |       33 |     40% |32, 50-59, 62-79, 82-94, 108, 123-137, 140-150 |
| src/docsmind/agent/\_\_init\_\_.py                              |        0 |        0 |    100% |           |
| src/docsmind/agent/agent.py                                     |      334 |       55 |     84% |118-120, 126-131, 139-141, 162-164, 170-172, 191-193, 199-201, 443, 445, 474-487, 503, 522, 538, 542, 555-557, 562, 587, 597, 600-602, 632, 652, 660-661, 727, 772, 778-781, 786, 789 |
| src/docsmind/agent/catalog.py                                   |       54 |        1 |     98% |        87 |
| src/docsmind/agent/harness/\_\_init\_\_.py                      |        0 |        0 |    100% |           |
| src/docsmind/agent/harness/context.py                           |       88 |        5 |     94% |87-90, 129 |
| src/docsmind/agent/harness/memory.py                            |       60 |        6 |     90% |48-50, 83, 87, 111 |
| src/docsmind/agent/harness/summarizer.py                        |       38 |        5 |     87% |43, 47-49, 66 |
| src/docsmind/agent/harness/tokens.py                            |       23 |        3 |     87% | 18-20, 28 |
| src/docsmind/agent/loop.py                                      |       69 |        3 |     96% |49, 55, 131 |
| src/docsmind/agent/orchestrator.py                              |       23 |        3 |     87% |     30-32 |
| src/docsmind/agent/planner.py                                   |       25 |        4 |     84% | 26-28, 34 |
| src/docsmind/agent/prompts.py                                   |       20 |        0 |    100% |           |
| src/docsmind/agent/sources.py                                   |       42 |        0 |    100% |           |
| src/docsmind/agent/subagents/\_\_init\_\_.py                    |        0 |        0 |    100% |           |
| src/docsmind/agent/subagents/change\_analysis/\_\_init\_\_.py   |        0 |        0 |    100% |           |
| src/docsmind/agent/subagents/change\_analysis/admit.py          |       45 |        9 |     80% |56, 71-73, 76-80 |
| src/docsmind/agent/subagents/change\_analysis/analyzer.py       |      873 |       97 |     89% |244-252, 278-279, 293-294, 430-431, 442, 453, 471, 473, 494, 517, 521, 536, 546, 569, 581-583, 614, 642, 651-652, 706, 709, 799-801, 823, 917-926, 930, 932, 937-938, 940-947, 974-975, 1012-1016, 1038-1040, 1047, 1073-1074, 1220, 1224, 1228-1229, 1271, 1275, 1277-1278, 1289, 1311, 1313, 1337-1342, 1348, 1365, 1390, 1398, 1410, 1418-1419, 1423, 1439 |
| src/docsmind/agent/subagents/change\_analysis/changelog.py      |      170 |       22 |     87% |37, 41, 53, 106, 120, 134, 155, 157-158, 167, 171-172, 194, 205, 218-220, 228-230, 276, 279 |
| src/docsmind/agent/subagents/change\_analysis/env.py            |       74 |        0 |    100% |           |
| src/docsmind/agent/subagents/change\_analysis/export.py         |       95 |        8 |     92% |61, 63, 66, 70-71, 78-79, 86 |
| src/docsmind/agent/subagents/change\_analysis/matching.py       |       20 |        0 |    100% |           |
| src/docsmind/agent/subagents/change\_analysis/prep.py           |      230 |       10 |     96% |96, 143, 285-286, 305, 331, 354, 368, 374-375 |
| src/docsmind/agent/subagents/change\_analysis/report.py         |      162 |       16 |     90% |34-37, 96, 119, 162, 179, 243-246, 254-259, 262, 264 |
| src/docsmind/agent/subagents/change\_analysis/report\_export.py |       70 |        3 |     96% |     48-50 |
| src/docsmind/agent/subagents/change\_analysis/rows.py           |       88 |        7 |     92% |38, 52-53, 61, 108, 113-114 |
| src/docsmind/agent/subagents/change\_analysis/scan.py           |       83 |       10 |     88% |61, 63-66, 68, 71, 131, 136, 138 |
| src/docsmind/agent/subagents/change\_analysis/verify.py         |      203 |       24 |     88% |117, 183, 199, 212, 238-241, 243-244, 247, 281-282, 307-309, 315-318, 324-326, 344 |
| src/docsmind/agent/subagents/specs.py                           |       31 |        0 |    100% |           |
| src/docsmind/agent/tools/\_\_init\_\_.py                        |       12 |        0 |    100% |           |
| src/docsmind/agent/tools/base.py                                |      108 |        6 |     94% |153, 169-173 |
| src/docsmind/agent/tools/change.py                              |      173 |       46 |     73% |63-93, 114-121, 131, 164-168, 170, 187, 198, 204, 213-214, 224, 235-236, 248 |
| src/docsmind/agent/tools/change\_table.py                       |      182 |        2 |     99% |   24, 314 |
| src/docsmind/agent/tools/delegate.py                            |       30 |        2 |     93% |    59, 61 |
| src/docsmind/agent/tools/documents.py                           |       69 |        5 |     93% |30, 67, 97, 101, 106 |
| src/docsmind/agent/tools/extract.py                             |       54 |        4 |     93% |32, 45-46, 68 |
| src/docsmind/agent/tools/files.py                               |      154 |        6 |     96% |105, 136, 156-158, 165-166 |
| src/docsmind/agent/tools/search.py                              |       77 |        8 |     90% |18, 22, 61, 64, 84, 87, 127, 139 |
| src/docsmind/agent/tools/web.py                                 |      236 |       68 |     71% |71-101, 155, 166, 170, 200-201, 210, 217, 226, 239-240, 257-258, 266-270, 283-312 |
| src/docsmind/agent/util.py                                      |       40 |        5 |     88% |29, 31, 44-45, 53 |
| src/docsmind/cli/\_\_init\_\_.py                                |        0 |        0 |    100% |           |
| src/docsmind/cli/app.py                                         |       37 |       37 |      0% |      5-69 |
| src/docsmind/cli/chat.py                                        |       32 |       32 |      0% |      1-44 |
| src/docsmind/cli/db.py                                          |       22 |       22 |      0% |      1-44 |
| src/docsmind/cli/diff.py                                        |       28 |       28 |      0% |      1-49 |
| src/docsmind/cli/doctor.py                                      |       61 |       61 |      0% |      8-94 |
| src/docsmind/cli/enrich.py                                      |       52 |       52 |      0% |      7-95 |
| src/docsmind/cli/ingest.py                                      |       15 |       15 |      0% |      1-27 |
| src/docsmind/cli/inspect.py                                     |      104 |      104 |      0% |    13-209 |
| src/docsmind/cli/serve.py                                       |        9 |        9 |      0% |      5-28 |
| src/docsmind/client.py                                          |       55 |       24 |     56% |31-32, 35, 46, 56, 61, 64, 92, 104-110, 113-115, 118-121, 125-131 |
| src/docsmind/config.py                                          |       81 |        1 |     99% |       155 |
| src/docsmind/domain/\_\_init\_\_.py                             |        0 |        0 |    100% |           |
| src/docsmind/domain/agent.py                                    |       87 |        0 |    100% |           |
| src/docsmind/domain/changes.py                                  |      135 |        1 |     99% |       180 |
| src/docsmind/domain/citations.py                                |       20 |        4 |     80% |     28-31 |
| src/docsmind/domain/documents.py                                |       78 |        0 |    100% |           |
| src/docsmind/domain/errors.py                                   |       16 |        0 |    100% |           |
| src/docsmind/domain/ports.py                                    |       29 |        0 |    100% |           |
| src/docsmind/domain/tables.py                                   |       36 |        0 |    100% |           |
| src/docsmind/enrichment/\_\_init\_\_.py                         |        2 |        0 |    100% |           |
| src/docsmind/enrichment/service.py                              |      191 |      155 |     19% |37-38, 51-55, 61, 65-67, 70-74, 77-81, 84-92, 96-104, 109-116, 150-153, 156-170, 180-196, 209-217, 220-221, 233-241, 244-259, 271-316, 329-330 |
| src/docsmind/ingestion/\_\_init\_\_.py                          |        0 |        0 |    100% |           |
| src/docsmind/ingestion/chunking/\_\_init\_\_.py                 |        0 |        0 |    100% |           |
| src/docsmind/ingestion/chunking/page.py                         |       44 |        3 |     93% | 68-69, 76 |
| src/docsmind/ingestion/chunking/structural.py                   |       20 |       20 |      0% |     11-61 |
| src/docsmind/ingestion/enrichment/\_\_init\_\_.py               |        0 |        0 |    100% |           |
| src/docsmind/ingestion/parsers/\_\_init\_\_.py                  |        0 |        0 |    100% |           |
| src/docsmind/ingestion/parsers/pdf.py                           |      149 |       31 |     79% |171, 279-280, 295, 323, 393-394, 429, 480-481, 489-556, 582-583, 594-595 |
| src/docsmind/ingestion/pipeline.py                              |       66 |        6 |     91% |91-94, 111-112, 123 |
| src/docsmind/pricing.py                                         |      128 |       10 |     92% |51-58, 67-68, 99 |
| src/docsmind/retrieval/\_\_init\_\_.py                          |        0 |        0 |    100% |           |
| src/docsmind/retrieval/fusion.py                                |       14 |        0 |    100% |           |
| src/docsmind/retrieval/hybrid.py                                |       20 |        9 |     55% |     35-45 |
| src/docsmind/retrieval/keyword.py                               |       26 |        0 |    100% |           |
| src/docsmind/server/\_\_init\_\_.py                             |        0 |        0 |    100% |           |
| src/docsmind/server/app.py                                      |       43 |       12 |     72% |56, 66-72, 78-87 |
| src/docsmind/server/jobs.py                                     |       76 |       41 |     46% |44, 47, 63-64, 67, 71-75, 78-87, 90-93, 96-114, 117-119 |
| src/docsmind/server/routes/\_\_init\_\_.py                      |        0 |        0 |    100% |           |
| src/docsmind/server/routes/changes.py                           |      174 |       20 |     89% |78, 97, 134, 150-159, 194-197, 222, 245, 249 |
| src/docsmind/server/routes/chat.py                              |       95 |       57 |     40% |29-30, 44-47, 51-52, 58-81, 86-96, 105-125, 130-135, 154-156, 161 |
| src/docsmind/server/routes/documents.py                         |      155 |       40 |     74% |30, 36-37, 45, 51-52, 93, 120-121, 126, 143, 145, 183, 191-201, 213-214, 226-230, 235-239, 244-248 |
| src/docsmind/server/routes/enrichment.py                        |       65 |       42 |     35% |29-36, 40-44, 49-55, 60-65, 70-78, 83-86, 91-94 |
| **TOTAL**                                                       | **7164** | **1718** | **76%** |           |


## Setup coverage badge

Below are examples of the badges you can use in your main branch `README` file.

### Direct image

[![Coverage badge](https://raw.githubusercontent.com/yauheniya-ai/docsmind/python-coverage-comment-action-data/badge.svg)](https://htmlpreview.github.io/?https://github.com/yauheniya-ai/docsmind/blob/python-coverage-comment-action-data/htmlcov/index.html)

This is the one to use if your repository is private or if you don't want to customize anything.

### [Shields.io](https://shields.io) Json Endpoint

[![Coverage badge](https://img.shields.io/endpoint?url=https://raw.githubusercontent.com/yauheniya-ai/docsmind/python-coverage-comment-action-data/endpoint.json)](https://htmlpreview.github.io/?https://github.com/yauheniya-ai/docsmind/blob/python-coverage-comment-action-data/htmlcov/index.html)

Using this one will allow you to [customize](https://shields.io/endpoint) the look of your badge.
It won't work with private repositories. It won't be refreshed more than once per five minutes.

### [Shields.io](https://shields.io) Dynamic Badge

[![Coverage badge](https://img.shields.io/badge/dynamic/json?color=brightgreen&label=coverage&query=%24.message&url=https%3A%2F%2Fraw.githubusercontent.com%2Fyauheniya-ai%2Fdocsmind%2Fpython-coverage-comment-action-data%2Fendpoint.json)](https://htmlpreview.github.io/?https://github.com/yauheniya-ai/docsmind/blob/python-coverage-comment-action-data/htmlcov/index.html)

This one will always be the same color. It won't work for private repos. I'm not even sure why we included it.

## What is that?

This branch is part of the
[python-coverage-comment-action](https://github.com/marketplace/actions/python-coverage-comment)
GitHub Action. All the files in this branch are automatically generated and may be
overwritten at any moment.