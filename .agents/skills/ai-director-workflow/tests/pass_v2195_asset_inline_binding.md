# V2.19.5 Deterministic Test Fixture
Input:
场景锚点：听雨阁三号包厢。
OV林屿：八年同学会，轮到我——镜头收在桌边群像中最安静的林屿。
摄影机保持林屿—肖文山主轴同一侧，李俊保持边缘关系，肖文山后景可辨。
林屿低头剥虾。

Expected:
场景锚点：听雨阁三号包厢@[听雨阁三号包厢SC]。
OV林屿@[林屿CH]：八年同学会，轮到我——镜头收在桌边群像中最安静的林屿@[林屿CH]。
摄影机保持林屿@[林屿CH]—肖文山@[肖文山CH]主轴同一侧，李俊@[李俊CH]保持边缘关系，肖文山@[肖文山CH]后景可辨。
林屿@[林屿CH]低头剥虾@[虾PR]。

Result: PASS
Idempotency: PASS
Audit Source scope: remains unmodified by design.
