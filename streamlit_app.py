"""Construtora × Inter — versão 4.1, arquivo único.

Todo o código, perfil de Wallace e referência de 240 prestações estão aqui.
Construtora: cem mensais pós-chaves, com juros simples.

Executar com seu Python instalado:
    python -m pip install -r requirements.txt
    python -m streamlit run app.py

Bibliotecas externas: streamlit>=1.49,<2; pandas>=2.2,<4; altair>=5,<7.
Não depende de motor.py, relatorios.py, CSVs ou diretório de dados.
"""
from __future__ import annotations


import csv
import io
import json
from collections import defaultdict
from dataclasses import dataclass, field, replace
from calendar import monthrange
from datetime import date, datetime
from decimal import Decimal, InvalidOperation, ROUND_HALF_UP
from functools import lru_cache
from pathlib import Path
from typing import Mapping
from urllib.parse import urlencode
from urllib.request import Request, urlopen
import zipfile
from dataclasses import asdict
from datetime import date
from decimal import Decimal
from zoneinfo import ZoneInfo
import altair as alt
import pandas as pd
import streamlit as st


# DADOS DE REFERÊNCIA INCORPORADOS
REFERENCIA_INTER_CSV = """parcela,amortizacao,juros,amortizacao_juros,seguros,tarifa,prestacao_total,saldo_devedor
1,1458.33,2922.50,4380.83,147.85,25.00,4553.69,348541.67
2,1458.33,2910.32,4368.65,147.53,25.00,4541.18,347083.33
3,1458.33,2898.15,4356.48,147.20,25.00,4528.68,345625.00
4,1458.33,2885.97,4344.30,146.87,25.00,4516.17,344166.67
5,1458.33,2873.79,4332.12,146.54,25.00,4503.67,342708.33
6,1458.33,2861.61,4319.94,146.21,25.00,4491.16,341250.00
7,1458.33,2849.44,4307.77,145.89,25.00,4478.66,339791.67
8,1458.33,2837.26,4295.59,145.56,25.00,4466.15,338333.33
9,1458.33,2825.08,4283.41,145.23,25.00,4453.65,336875.00
10,1458.33,2812.91,4271.24,144.90,25.00,4441.14,335416.67
11,1458.33,2800.73,4259.06,144.57,25.00,4428.64,333958.33
12,1458.33,2788.55,4246.88,144.25,25.00,4416.13,332500.00
13,1458.33,2776.38,4234.71,143.92,25.00,4403.63,331041.67
14,1458.33,2764.20,4222.53,143.59,25.00,4391.12,329583.33
15,1458.33,2752.02,4210.35,143.26,25.00,4378.62,328125.00
16,1458.33,2739.84,4198.17,142.93,25.00,4366.11,326666.67
17,1458.33,2727.67,4186.00,142.61,25.00,4353.61,325208.33
18,1458.33,2715.49,4173.82,142.28,25.00,4341.10,323750.00
19,1458.33,2703.31,4161.64,141.95,25.00,4328.60,322291.67
20,1458.33,2691.14,4149.47,141.62,25.00,4316.09,320833.33
21,1458.33,2678.96,4137.29,141.29,25.00,4303.59,319375.00
22,1458.33,2666.78,4125.11,140.97,25.00,4291.08,317916.67
23,1458.33,2654.60,4112.93,140.64,25.00,4278.57,316458.33
24,1458.33,2642.43,4100.76,140.31,25.00,4266.07,315000.00
25,1458.33,2630.25,4088.58,139.98,25.00,4253.56,313541.67
26,1458.33,2618.07,4076.40,139.65,25.00,4241.06,312083.33
27,1458.33,2605.90,4064.23,139.33,25.00,4228.55,310625.00
28,1458.33,2593.72,4052.05,139.00,25.00,4216.05,309166.67
29,1458.33,2581.54,4039.87,138.67,25.00,4203.54,307708.33
30,1458.33,2569.36,4027.69,138.34,25.00,4191.04,306250.00
31,1458.33,2557.19,4015.52,138.01,25.00,4178.53,304791.67
32,1458.33,2545.01,4003.34,137.69,25.00,4166.03,303333.33
33,1458.33,2532.83,3991.16,137.36,25.00,4153.52,301875.00
34,1458.33,2520.66,3978.99,137.03,25.00,4141.02,300416.67
35,1458.33,2508.48,3966.81,136.70,25.00,4128.51,298958.33
36,1458.33,2496.30,3954.63,136.37,25.00,4116.01,297500.00
37,1458.33,2484.13,3942.46,136.05,25.00,4103.50,296041.67
38,1458.33,2471.95,3930.28,135.72,25.00,4091.00,294583.33
39,1458.33,2459.77,3918.10,135.39,25.00,4078.49,293125.00
40,1458.33,2447.59,3905.92,135.06,25.00,4065.99,291666.67
41,1458.33,2435.42,3893.75,134.73,25.00,4053.48,290208.33
42,1458.33,2423.24,3881.57,134.41,25.00,4040.98,288750.00
43,1458.33,2411.06,3869.39,134.08,25.00,4028.47,287291.67
44,1458.33,2398.89,3857.22,133.75,25.00,4015.97,285833.33
45,1458.33,2386.71,3845.04,133.42,25.00,4003.46,284375.00
46,1458.33,2374.53,3832.86,133.09,25.00,3990.96,282916.67
47,1458.33,2362.35,3820.68,132.77,25.00,3978.45,281458.33
48,1458.33,2350.18,3808.51,132.44,25.00,3965.95,280000.00
49,1458.33,2338.00,3796.33,132.11,25.00,3953.44,278541.67
50,1458.33,2325.82,3784.15,131.78,25.00,3940.94,277083.33
51,1458.33,2313.65,3771.98,131.45,25.00,3928.43,275625.00
52,1458.33,2301.47,3759.80,131.13,25.00,3915.93,274166.67
53,1458.33,2289.29,3747.62,177.85,25.00,3950.47,272708.33
54,1458.33,2277.11,3735.44,177.27,25.00,3937.71,271250.00
55,1458.33,2264.94,3723.27,176.69,25.00,3924.96,269791.67
56,1458.33,2252.76,3711.09,176.11,25.00,3912.20,268333.33
57,1458.33,2240.58,3698.91,175.53,25.00,3899.45,266875.00
58,1458.33,2228.41,3686.74,174.95,25.00,3886.69,265416.67
59,1458.33,2216.23,3674.56,174.38,25.00,3873.94,263958.33
60,1458.33,2204.05,3662.38,173.80,25.00,3861.18,262500.00
61,1458.33,2191.88,3650.21,173.22,25.00,3848.43,261041.67
62,1458.33,2179.70,3638.03,172.64,25.00,3835.67,259583.33
63,1458.33,2167.52,3625.85,172.06,25.00,3822.92,258125.00
64,1458.33,2155.34,3613.67,171.48,25.00,3810.16,256666.67
65,1458.33,2143.17,3601.50,170.91,25.00,3797.41,255208.33
66,1458.33,2130.99,3589.32,170.33,25.00,3784.65,253750.00
67,1458.33,2118.81,3577.14,169.75,25.00,3771.90,252291.67
68,1458.33,2106.64,3564.97,169.17,25.00,3759.14,250833.33
69,1458.33,2094.46,3552.79,168.59,25.00,3746.39,249375.00
70,1458.33,2082.28,3540.61,168.02,25.00,3733.63,247916.67
71,1458.33,2070.10,3528.43,167.44,25.00,3720.87,246458.33
72,1458.33,2057.93,3516.26,166.86,25.00,3708.12,245000.00
73,1458.33,2045.75,3504.08,166.28,25.00,3695.36,243541.67
74,1458.33,2033.57,3491.90,165.70,25.00,3682.61,242083.33
75,1458.33,2021.40,3479.73,165.12,25.00,3669.85,240625.00
76,1458.33,2009.22,3467.55,164.55,25.00,3657.10,239166.67
77,1458.33,1997.04,3455.37,163.97,25.00,3644.34,237708.33
78,1458.33,1984.86,3443.19,163.39,25.00,3631.59,236250.00
79,1458.33,1972.69,3431.02,162.81,25.00,3618.83,234791.67
80,1458.33,1960.51,3418.84,162.23,25.00,3606.08,233333.33
81,1458.33,1948.33,3406.66,161.65,25.00,3593.32,231875.00
82,1458.33,1936.16,3394.49,161.08,25.00,3580.57,230416.67
83,1458.33,1923.98,3382.31,160.50,25.00,3567.81,228958.33
84,1458.33,1911.80,3370.13,159.92,25.00,3555.06,227500.00
85,1458.33,1899.63,3357.96,159.34,25.00,3542.30,226041.67
86,1458.33,1887.45,3345.78,158.76,25.00,3529.54,224583.33
87,1458.33,1875.27,3333.60,158.19,25.00,3516.79,223125.00
88,1458.33,1863.09,3321.42,157.61,25.00,3504.03,221666.67
89,1458.33,1850.92,3309.25,157.03,25.00,3491.28,220208.33
90,1458.33,1838.74,3297.07,156.45,25.00,3478.52,218750.00
91,1458.33,1826.56,3284.89,155.87,25.00,3465.77,217291.67
92,1458.33,1814.39,3272.72,155.29,25.00,3453.01,215833.33
93,1458.33,1802.21,3260.54,154.72,25.00,3440.26,214375.00
94,1458.33,1790.03,3248.36,154.14,25.00,3427.50,212916.67
95,1458.33,1777.85,3236.18,153.56,25.00,3414.75,211458.33
96,1458.33,1765.68,3224.01,152.98,25.00,3401.99,210000.00
97,1458.33,1753.50,3211.83,152.40,25.00,3389.24,208541.67
98,1458.33,1741.32,3199.65,151.82,25.00,3376.48,207083.33
99,1458.33,1729.15,3187.48,151.25,25.00,3363.73,205625.00
100,1458.33,1716.97,3175.30,150.67,25.00,3350.97,204166.67
101,1458.33,1704.79,3163.12,150.09,25.00,3338.22,202708.33
102,1458.33,1692.61,3150.94,149.51,25.00,3325.46,201250.00
103,1458.33,1680.44,3138.77,148.93,25.00,3312.70,199791.67
104,1458.33,1668.26,3126.59,148.36,25.00,3299.95,198333.33
105,1458.33,1656.08,3114.41,147.78,25.00,3287.19,196875.00
106,1458.33,1643.91,3102.24,147.20,25.00,3274.44,195416.67
107,1458.33,1631.73,3090.06,146.62,25.00,3261.68,193958.33
108,1458.33,1619.55,3077.88,146.04,25.00,3248.93,192500.00
109,1458.33,1607.38,3065.71,145.46,25.00,3236.17,191041.67
110,1458.33,1595.20,3053.53,144.89,25.00,3223.42,189583.33
111,1458.33,1583.02,3041.35,144.31,25.00,3210.66,188125.00
112,1458.33,1570.84,3029.17,143.73,25.00,3197.91,186666.67
113,1458.33,1558.67,3017.00,197.86,25.00,3239.86,185208.33
114,1458.33,1546.49,3004.82,196.86,25.00,3226.68,183750.00
115,1458.33,1534.31,2992.64,195.85,25.00,3213.50,182291.67
116,1458.33,1522.14,2980.47,194.85,25.00,3200.32,180833.33
117,1458.33,1509.96,2968.29,193.84,25.00,3187.13,179375.00
118,1458.33,1497.78,2956.11,192.84,25.00,3173.95,177916.67
119,1458.33,1485.60,2943.93,191.83,25.00,3160.77,176458.33
120,1458.33,1473.43,2931.76,190.82,25.00,3147.58,175000.00
121,1458.33,1461.25,2919.58,189.82,25.00,3134.40,173541.67
122,1458.33,1449.07,2907.40,188.81,25.00,3121.22,172083.33
123,1458.33,1436.90,2895.23,187.81,25.00,3108.04,170625.00
124,1458.33,1424.72,2883.05,186.80,25.00,3094.85,169166.67
125,1458.33,1412.54,2870.87,185.80,25.00,3081.67,167708.33
126,1458.33,1400.36,2858.69,184.79,25.00,3068.49,166250.00
127,1458.33,1388.19,2846.52,183.78,25.00,3055.30,164791.67
128,1458.33,1376.01,2834.34,182.78,25.00,3042.12,163333.33
129,1458.33,1363.83,2822.16,181.77,25.00,3028.94,161875.00
130,1458.33,1351.66,2809.99,180.77,25.00,3015.76,160416.67
131,1458.33,1339.48,2797.81,179.76,25.00,3002.57,158958.33
132,1458.33,1327.30,2785.63,178.76,25.00,2989.39,157500.00
133,1458.33,1315.13,2773.46,177.75,25.00,2976.21,156041.67
134,1458.33,1302.95,2761.28,176.74,25.00,2963.03,154583.33
135,1458.33,1290.77,2749.10,175.74,25.00,2949.84,153125.00
136,1458.33,1278.59,2736.92,174.73,25.00,2936.66,151666.67
137,1458.33,1266.42,2724.75,173.73,25.00,2923.48,150208.33
138,1458.33,1254.24,2712.57,172.72,25.00,2910.29,148750.00
139,1458.33,1242.06,2700.39,171.72,25.00,2897.11,147291.67
140,1458.33,1229.89,2688.22,170.71,25.00,2883.93,145833.33
141,1458.33,1217.71,2676.04,169.70,25.00,2870.75,144375.00
142,1458.33,1205.53,2663.86,168.70,25.00,2857.56,142916.67
143,1458.33,1193.35,2651.68,167.69,25.00,2844.38,141458.33
144,1458.33,1181.18,2639.51,166.69,25.00,2831.20,140000.00
145,1458.33,1169.00,2627.33,165.68,25.00,2818.02,138541.67
146,1458.33,1156.82,2615.15,164.68,25.00,2804.83,137083.33
147,1458.33,1144.65,2602.98,163.67,25.00,2791.65,135625.00
148,1458.33,1132.47,2590.80,162.66,25.00,2778.47,134166.67
149,1458.33,1120.29,2578.62,161.66,25.00,2765.28,132708.33
150,1458.33,1108.11,2566.44,160.65,25.00,2752.10,131250.00
151,1458.33,1095.94,2554.27,159.65,25.00,2738.92,129791.67
152,1458.33,1083.76,2542.09,158.64,25.00,2725.74,128333.33
153,1458.33,1071.58,2529.91,157.64,25.00,2712.55,126875.00
154,1458.33,1059.41,2517.74,156.63,25.00,2699.37,125416.67
155,1458.33,1047.23,2505.56,155.63,25.00,2686.19,123958.33
156,1458.33,1035.05,2493.38,154.62,25.00,2673.01,122500.00
157,1458.33,1022.88,2481.21,153.61,25.00,2659.82,121041.67
158,1458.33,1010.70,2469.03,152.61,25.00,2646.64,119583.33
159,1458.33,998.52,2456.85,151.60,25.00,2633.46,118125.00
160,1458.33,986.34,2444.67,150.60,25.00,2620.27,116666.67
161,1458.33,974.17,2432.50,149.59,25.00,2607.09,115208.33
162,1458.33,961.99,2420.32,148.59,25.00,2593.91,113750.00
163,1458.33,949.81,2408.14,147.58,25.00,2580.73,112291.67
164,1458.33,937.64,2395.97,146.57,25.00,2567.54,110833.33
165,1458.33,925.46,2383.79,145.57,25.00,2554.36,109375.00
166,1458.33,913.28,2371.61,144.56,25.00,2541.18,107916.67
167,1458.33,901.10,2359.43,143.56,25.00,2527.99,106458.33
168,1458.33,888.93,2347.26,142.55,25.00,2514.81,105000.00
169,1458.33,876.75,2335.08,141.55,25.00,2501.63,103541.67
170,1458.33,864.57,2322.90,140.54,25.00,2488.45,102083.33
171,1458.33,852.40,2310.73,139.53,25.00,2475.26,100625.00
172,1458.33,840.22,2298.55,138.53,25.00,2462.08,99166.67
173,1458.33,828.04,2286.37,174.65,25.00,2486.03,97708.33
174,1458.33,815.86,2274.19,173.10,25.00,2472.30,96250.00
175,1458.33,803.69,2262.02,171.55,25.00,2458.57,94791.67
176,1458.33,791.51,2249.84,170.00,25.00,2444.84,93333.33
177,1458.33,779.33,2237.66,168.44,25.00,2431.11,91875.00
178,1458.33,767.16,2225.49,166.89,25.00,2417.38,90416.67
179,1458.33,754.98,2213.31,165.34,25.00,2403.65,88958.33
180,1458.33,742.80,2201.13,163.79,25.00,2389.93,87500.00
181,1458.33,730.63,2188.96,162.24,25.00,2376.20,86041.67
182,1458.33,718.45,2176.78,160.69,25.00,2362.47,84583.33
183,1458.33,706.27,2164.60,159.13,25.00,2348.74,83125.00
184,1458.33,694.09,2152.42,157.58,25.00,2335.01,81666.67
185,1458.33,681.92,2140.25,156.03,25.00,2321.28,80208.33
186,1458.33,669.74,2128.07,154.48,25.00,2307.55,78750.00
187,1458.33,657.56,2115.89,152.93,25.00,2293.82,77291.67
188,1458.33,645.39,2103.72,151.38,25.00,2280.10,75833.33
189,1458.33,633.21,2091.54,149.82,25.00,2266.37,74375.00
190,1458.33,621.03,2079.36,148.27,25.00,2252.64,72916.67
191,1458.33,608.85,2067.18,146.72,25.00,2238.91,71458.33
192,1458.33,596.68,2055.01,145.17,25.00,2225.18,70000.00
193,1458.33,584.50,2042.83,143.62,25.00,2211.45,68541.67
194,1458.33,572.32,2030.65,142.07,25.00,2197.72,67083.33
195,1458.33,560.15,2018.48,140.51,25.00,2183.99,65625.00
196,1458.33,547.97,2006.30,138.96,25.00,2170.27,64166.67
197,1458.33,535.79,1994.12,137.41,25.00,2156.54,62708.33
198,1458.33,523.61,1981.94,135.86,25.00,2142.81,61250.00
199,1458.33,511.44,1969.77,134.31,25.00,2129.08,59791.67
200,1458.33,499.26,1957.59,132.76,25.00,2115.35,58333.33
201,1458.33,487.08,1945.41,131.20,25.00,2101.62,56875.00
202,1458.33,474.91,1933.24,129.65,25.00,2087.89,55416.67
203,1458.33,462.73,1921.06,128.10,25.00,2074.16,53958.33
204,1458.33,450.55,1908.88,126.55,25.00,2060.44,52500.00
205,1458.33,438.38,1896.71,125.00,25.00,2046.71,51041.67
206,1458.33,426.20,1884.53,123.45,25.00,2032.98,49583.33
207,1458.33,414.02,1872.35,121.89,25.00,2019.25,48125.00
208,1458.33,401.84,1860.17,120.34,25.00,2005.52,46666.67
209,1458.33,389.67,1848.00,118.79,25.00,1991.79,45208.33
210,1458.33,377.49,1835.82,117.24,25.00,1978.06,43750.00
211,1458.33,365.31,1823.64,115.69,25.00,1964.33,42291.67
212,1458.33,353.14,1811.47,114.14,25.00,1950.61,40833.33
213,1458.33,340.96,1799.29,112.58,25.00,1936.88,39375.00
214,1458.33,328.78,1787.11,111.03,25.00,1923.15,37916.67
215,1458.33,316.60,1774.93,109.48,25.00,1909.42,36458.33
216,1458.33,304.43,1762.76,107.93,25.00,1895.69,35000.00
217,1458.33,292.25,1750.58,106.38,25.00,1881.96,33541.67
218,1458.33,280.07,1738.40,104.83,25.00,1868.23,32083.33
219,1458.33,267.90,1726.23,103.27,25.00,1854.50,30625.00
220,1458.33,255.72,1714.05,101.72,25.00,1840.78,29166.67
221,1458.33,243.54,1701.87,100.17,25.00,1827.05,27708.33
222,1458.33,231.36,1689.69,98.62,25.00,1813.32,26250.00
223,1458.33,219.19,1677.52,97.07,25.00,1799.59,24791.67
224,1458.33,207.01,1665.34,95.52,25.00,1785.86,23333.33
225,1458.33,194.83,1653.16,93.96,25.00,1772.13,21875.00
226,1458.33,182.66,1640.99,92.41,25.00,1758.40,20416.67
227,1458.33,170.48,1628.81,90.86,25.00,1744.67,18958.33
228,1458.33,158.30,1616.63,89.31,25.00,1730.95,17500.00
229,1458.33,146.13,1604.46,87.76,25.00,1717.22,16041.67
230,1458.33,133.95,1592.28,86.21,25.00,1703.49,14583.33
231,1458.33,121.77,1580.10,84.65,25.00,1689.76,13125.00
232,1458.33,109.59,1567.92,83.10,25.00,1676.03,11666.67
233,1458.33,97.42,1555.75,85.39,25.00,1666.14,10208.33
234,1458.33,85.24,1543.57,83.36,25.00,1651.93,8750.00
235,1458.33,73.06,1531.39,81.33,25.00,1637.73,7291.67
236,1458.33,60.89,1519.22,79.30,25.00,1623.52,5833.33
237,1458.33,48.71,1507.04,77.27,25.00,1609.31,4375.00
238,1458.33,36.53,1494.86,75.23,25.00,1595.10,2916.67
239,1458.33,24.35,1482.68,73.20,25.00,1580.89,1458.33
240,1458.33,12.18,1470.51,71.17,25.00,1566.68,0.00
"""


# CÁLCULOS E REGRAS FINANCEIRAS
ZERO = Decimal("0")
CENTAVO = Decimal("0.01")
PRAZO_CONSTRUTORA = 100


def decimal(valor) -> Decimal:
    try:
        numero = Decimal(str(valor))
    except (InvalidOperation, ValueError, TypeError) as exc:
        raise ValueError("Informe um número válido.") from exc
    if not numero.is_finite():
        raise ValueError("Valores infinitos ou ausentes não são permitidos.")
    return numero


def dinheiro(valor) -> Decimal:
    return decimal(valor).quantize(CENTAVO, rounding=ROUND_HALF_UP)


def reais(valor) -> str:
    return (f"R$ {dinheiro(valor):,.2f}".replace(",", "X")
            .replace(".", ",").replace("X", "."))


def mes(data: date) -> date:
    return date(data.year, data.month, 1)


def somar_meses(data: date, quantidade: int) -> date:
    absoluto = data.year * 12 + data.month - 1 + quantidade
    ano, indice = divmod(absoluto, 12)
    return date(ano, indice + 1, 1)


def vencimento(data: date, quantidade: int = 0) -> date:
    """Avança meses preservando o dia de vencimento, limitado ao fim do mês."""
    primeiro = somar_meses(data, quantidade)
    return date(primeiro.year, primeiro.month,
                min(data.day, monthrange(primeiro.year, primeiro.month)[1]))


def distancia_meses(inicio: date, fim: date) -> int:
    return (fim.year - inicio.year) * 12 + fim.month - inicio.month


def dividir_centavos(total: Decimal, numero: int) -> list[Decimal]:
    """Ajusta a última parcela; a soma precisa ser exatamente o total informado."""
    if numero < 1:
        raise ValueError("O número de parcelas deve ser positivo.")
    total = dinheiro(total)
    primeira = dinheiro(total / numero)
    # Para valores pequenos, não gerar uma última parcela negativa.
    if primeira * (numero - 1) > total:
        primeira = (total / numero).quantize(CENTAVO, rounding="ROUND_DOWN")
    return [primeira] * (numero - 1) + [total - primeira * (numero - 1)]


@dataclass(frozen=True)
class Extra:
    mes_pre: int
    valor: Decimal
    descricao: str = "Extra"
    tipo: str = "extra"


@dataclass(frozen=True)
class Evento:
    data: date
    base: Decimal
    fase: str
    numero: int = 0


@dataclass(frozen=True)
class DespesaProgramada:
    data: date
    valor: Decimal
    descricao: str = "Registro / custo paralelo"


@dataclass(frozen=True)
class Contrato:
    valor_imovel: Decimal = Decimal("455750.00")
    entrada: Decimal = Decimal("22270.54")
    parcelas_entrada: int = 3  # zero significa entrada à vista na assinatura
    assinatura: date = date(2025, 4, 1)  # mês-base; assinatura exata não consta no extrato
    primeira_parcela: date = date(2025, 5, 8)
    total_pre: Decimal = Decimal("123017.46")  # G.1.D + E + F; exclui entrada
    meses_pre: int = 17
    meses_pos: int = 100
    extras: tuple[Extra, ...] = (
        Extra(5, Decimal("6000"), "Semestral 1", "semestral"),
        Extra(11, Decimal("6000"), "Semestral 2", "semestral"),
        Extra(17, Decimal("43300"), "Chaves", "chaves"),
    )
    juros_simples_pos_mensal: Decimal = Decimal("0.01")
    inicio_correcao: date = date(2025, 5, 1)
    ordem_correcao: str = "depois"
    despesas_extras_pos: Decimal = ZERO
    data_chaves: date | None = None
    hipotese_quitacao: str = "principal_corrigido"
    data_habite_se: date | None = None
    regime_juros: str = "simples"
    valores_entrada: tuple[Decimal, ...] = ()
    despesas_programadas: tuple[DespesaProgramada, ...] = ()
    seguro_mensal_construtora: Decimal = ZERO

    @property
    def saldo_base_pos(self) -> Decimal:
        return dinheiro(self.valor_imovel - self.entrada - self.total_pre)

    @property
    def valor_chaves(self) -> Decimal:
        return sum((e.valor for e in self.extras if e.tipo == "chaves"), ZERO)

    @property
    def meses_ate_chaves(self) -> int:
        return self.parcelas_entrada + self.meses_pre

    @property
    def fim_pre(self) -> date:
        if self.meses_ate_chaves == 0:
            return mes(self.assinatura)
        return vencimento(self.primeira_parcela, self.meses_ate_chaves - 1)

    @property
    def primeira_pos(self) -> date:
        return vencimento(self.primeira_parcela, self.meses_ate_chaves)

    @property
    def chaves(self) -> date:
        if self.data_chaves is not None:
            return self.data_chaves
        if self.valor_chaves == 0:
            return self.fim_pre
        primeiro = mes(self.primeira_pos)
        return date(primeiro.year, primeiro.month, min(30, monthrange(primeiro.year, primeiro.month)[1]))

    @property
    def primeira_inter(self) -> date:
        primeiro = somar_meses(self.chaves, 1)
        return date(primeiro.year, primeiro.month,
                    min(self.primeira_parcela.day, monthrange(primeiro.year, primeiro.month)[1]))

    @property
    def fim(self) -> date:
        return vencimento(self.primeira_pos, self.meses_pos - 1)

    def validar(self):
        if self.data_habite_se is not None and not isinstance(self.data_habite_se,date):
            raise ValueError("Informe uma data válida para o marco do habite-se.")
        if self.regime_juros != "simples":
            raise ValueError("Este projeto usa apenas juros simples na construtora.")
        if decimal(self.seguro_mensal_construtora)<0:
            raise ValueError("O seguro da construtora não pode ser negativo.")
        if self.valores_entrada:
            if len(self.valores_entrada)!=self.parcelas_entrada or sum(self.valores_entrada,ZERO)!=self.entrada:
                raise ValueError("Os valores individuais da entrada devem fechar no total e na quantidade informados.")
            if any(v<0 or dinheiro(v)!=v for v in self.valores_entrada):
                raise ValueError("Parcelas da entrada devem ser não negativas e ter até dois decimais.")
        for despesa in self.despesas_programadas:
            if not isinstance(despesa.data,date) or despesa.data < mes(self.assinatura):
                raise ValueError("Data inválida em despesa programada.")
            if decimal(despesa.valor)<0 or dinheiro(despesa.valor)!=despesa.valor:
                raise ValueError("Despesa programada inválida.")
        if self.hipotese_quitacao not in ("principal_corrigido", "juros_decorridos"):
            raise ValueError("Escolha uma hipótese de quitação reconhecida.")
        if any(type(getattr(self, nome)) is not int for nome in ("parcelas_entrada", "meses_pre", "meses_pos")):
            raise ValueError("As quantidades de meses devem ser inteiras.")
        for nome in ("valor_imovel", "entrada", "total_pre", "despesas_extras_pos"):
            valor = decimal(getattr(self, nome))
            if valor < 0 or dinheiro(valor) != valor:
                raise ValueError(f"{nome}: use um valor não negativo com até dois decimais.")
        if self.valor_imovel <= 0:
            raise ValueError("O valor do imóvel deve ser positivo.")
        if not 0 <= self.parcelas_entrada <= 120:
            raise ValueError("A entrada deve ter de 0 a 120 parcelas.")
        if not 0 <= self.meses_pre <= 240 or not 1 <= self.meses_pos <= 420:
            raise ValueError("Use até 240 meses pré-chaves e de 1 a 420 meses pós-chaves.")
        if self.entrada + self.total_pre >= self.valor_imovel:
            raise ValueError("Entrada + pré-chaves devem deixar um saldo positivo para comparar.")
        if mes(self.primeira_parcela) <= mes(self.assinatura):
            raise ValueError("A primeira parcela deve ser em mês posterior à assinatura.")
        if mes(self.inicio_correcao) <= mes(self.assinatura):
            raise ValueError("A correção deve começar em mês posterior à assinatura.")
        if self.data_chaves is not None and not isinstance(self.data_chaves, date):
            raise ValueError("A data de vencimento das chaves é inválida.")
        if mes(self.chaves) < mes(self.fim_pre) or self.chaves > self.fim:
            raise ValueError("As chaves devem vencer entre o último mês pré e a última mensal final.")
        if self.ordem_correcao not in ("antes", "depois"):
            raise ValueError("Escolha correção antes ou depois do pagamento.")
        if not ZERO <= decimal(self.juros_simples_pos_mensal) <= Decimal("1"):
            raise ValueError("Os juros simples da construtora devem estar entre 0% e 100% ao mês.")
        if self.meses_pre == 0 and (self.total_pre != self.valor_chaves or any(e.tipo!="chaves" for e in self.extras)):
            raise ValueError("Sem mensais iniciais, o total da fase inicial deve corresponder apenas à parcela na entrega.")
        for extra in self.extras:
            if extra.tipo not in ("extra", "semestral", "chaves"):
                raise ValueError("Tipo de parcela extra desconhecido.")
            if extra.tipo == "chaves" and extra.mes_pre != self.meses_pre:
                raise ValueError("Use o campo de vencimento próprio para a parcela de chaves.")
            if type(extra.mes_pre) is not int or (extra.tipo!="chaves" and not 1 <= extra.mes_pre <= self.meses_pre):
                raise ValueError(f"Extra '{extra.descricao}' fora dos meses da fase pré-chaves.")
            if decimal(extra.valor) < 0 or dinheiro(extra.valor) != extra.valor:
                raise ValueError("Os extras devem ser não negativos, com até dois decimais.")
        if sum((e.valor for e in self.extras), ZERO) > self.total_pre:
            raise ValueError("Os extras ultrapassam o total pré-chaves, que já deve incluí-los.")


@dataclass(frozen=True)
class Inter:
    nominal_anual_pct: Decimal = Decimal("10.02")
    despesas_financiadas: Decimal = Decimal("5000.00")
    tarifa_mensal: Decimal = Decimal("25.00")
    seguro_modo: str = "perfil_pdf"
    dfi_estimado: Decimal = Decimal("69.14")
    seguro_fixo: Decimal = Decimal("147.85")
    entrada_compra: Decimal = Decimal("113937.50")
    prazo_meses: int = 240
    financiar_chaves: bool = True
    apos_parcela: int = 0

    @property
    def taxa_mensal(self) -> Decimal:
        return self.nominal_anual_pct / Decimal("1200")

    @property
    def efetiva_anual_pct(self) -> Decimal:
        return ((1 + self.taxa_mensal) ** 12 - 1) * 100

    def validar(self):
        if type(self.apos_parcela) is not int or self.apos_parcela < 0:
            raise ValueError("Informe uma quantidade inteira de parcelas antes da transferência.")
        if type(self.prazo_meses) is not int or not 1 <= self.prazo_meses <= 420:
            raise ValueError("O prazo escolhido do Inter deve ser de 1 a 420 meses.")
        if type(self.financiar_chaves) is not bool:
            raise ValueError("A opção de financiar as chaves deve ser verdadeira ou falsa.")
        if not ZERO <= decimal(self.nominal_anual_pct) <= 100:
            raise ValueError("Taxa nominal anual do Inter inválida.")
        for nome in ("despesas_financiadas", "tarifa_mensal", "dfi_estimado", "seguro_fixo", "entrada_compra"):
            valor = decimal(getattr(self, nome))
            if valor < 0 or dinheiro(valor) != valor:
                raise ValueError(f"{nome}: use um valor não negativo com até dois decimais.")
        if self.seguro_modo not in ("perfil_pdf", "fixo"):
            raise ValueError("Modelo de seguro desconhecido.")
        if self.seguro_modo == "perfil_pdf" and self.dfi_estimado > Decimal("71.17"):
            raise ValueError("A parte fixa estimada não pode superar o menor seguro do PDF (R$ 71,17).")


@dataclass
class Indices:
    incc_mensal: Decimal = Decimal("0.005446")
    ipca_mensal: Decimal = Decimal("0.004669")
    defasagem: int = 2
    historico: dict[str, dict[str, Decimal]] = field(default_factory=dict)
    piso_zero: bool = False
    defasagem_incc: int | None = None
    defasagem_banco: int | None = None

    def validar(self):
        for valor in (self.defasagem_incc,self.defasagem_banco):
            if valor is not None and (type(valor) is not int or not 0 <= valor <= 12):
                raise ValueError("As defasagens específicas devem estar entre zero e 12 meses.")
        if type(self.piso_zero) is not bool:
            raise ValueError("O piso zero deve ser verdadeiro ou falso.")
        if type(self.defasagem) is not int or not 0 <= self.defasagem <= 12:
            raise ValueError("A defasagem deve estar entre zero e 12 meses.")
        for valor in [self.incc_mensal, self.ipca_mensal]:
            if not Decimal("-1") < decimal(valor) <= Decimal("1"):
                raise ValueError("Os índices mensais devem ser maiores que -100% e até 100%.")
        for chave, valores in self.historico.items():
            _parse_mes(chave)
            for indice, valor in valores.items():
                if indice not in ("INCC", "IPCA") or not Decimal("-1") < decimal(valor) <= 1:
                    raise ValueError("Índice histórico inválido.")

    def obter(self, data: date, nome: str, banco: bool = False) -> tuple[Decimal, str, str]:
        atraso=self.defasagem_banco if banco else self.defasagem_incc if nome=="INCC" else self.defasagem
        referencia = somar_meses(data, -(self.defasagem if atraso is None else atraso)).strftime("%Y-%m")
        registro = self.historico.get(referencia, {})
        if nome in registro:
            taxa, origem = registro[nome], "Histórico informado"
        else:
            taxa = self.incc_mensal if nome == "INCC" else self.ipca_mensal
            origem = "Projeção"
        if self.piso_zero and taxa < 0:
            taxa, origem = ZERO, origem + " / piso zero"
        return taxa, origem, referencia


@dataclass(frozen=True)
class Linha:
    data: date
    fase: str
    saldo_inicial: Decimal = ZERO
    base: Decimal = ZERO
    correcao_paga: Decimal = ZERO
    correcao_gerada: Decimal = ZERO
    juros: Decimal = ZERO
    seguros: Decimal = ZERO
    tarifas: Decimal = ZERO
    saldo_final: Decimal = ZERO
    indice: str = ""
    taxa_indice: Decimal = ZERO
    origem: str = ""
    referencia_indice: str = ""
    numero: int = 0
    taxa_juros_aplicada: Decimal = ZERO

    @property
    def amortizacao(self) -> Decimal:
        return self.base + self.correcao_paga

    @property
    def pagamento(self) -> Decimal:
        return self.amortizacao + self.juros + self.seguros + self.tarifas


@dataclass(frozen=True)
class Cenario:
    nome: str
    linhas: tuple[Linha, ...]
    saldo_financiado: Decimal
    parcelas_banco: int = 0
    despesas_financiadas: Decimal = ZERO
    chaves_incorporadas_base: Decimal = ZERO
    chaves_incorporadas_corrigidas: Decimal = ZERO
    data_transferencia: date | None = None
    base_transferida: Decimal = ZERO
    correcao_transferida: Decimal = ZERO
    parcelas_finais_pagas: int = 0
    juros_quitacao_financiados: Decimal = ZERO

    @property
    def total(self) -> Decimal:
        return sum((l.pagamento for l in self.linhas), ZERO)

    @property
    def maior_mes(self) -> Decimal:
        agrupado = defaultdict(lambda: ZERO)
        for linha in self.linhas:
            agrupado[mes(linha.data)] += linha.pagamento
        return max(agrupado.values(), default=ZERO)

    def total_coluna(self, nome: str) -> Decimal:
        return sum((getattr(l, nome) for l in self.linhas), ZERO)


def montar_agenda(c: Contrato) -> list[Evento]:
    c.validar()
    agenda = []
    if c.parcelas_entrada:
        for i, valor in enumerate(c.valores_entrada or dividir_centavos(c.entrada, c.parcelas_entrada)):
            agenda.append(Evento(vencimento(c.primeira_parcela, i), valor, "Entrada", i + 1))
    extras = defaultdict(lambda: ZERO)
    for e in c.extras:
        if e.tipo != "chaves":
            extras[e.mes_pre] += e.valor
    if c.meses_pre:
        restante = c.total_pre - sum((e.valor for e in c.extras), ZERO)
        for i, valor in enumerate(dividir_centavos(restante, c.meses_pre)):
            agenda.append(Evento(vencimento(c.primeira_parcela, c.parcelas_entrada + i),
                                 valor + extras[i + 1], "Pré-chaves", i + 1))
    if c.valor_chaves:
        agenda.append(Evento(c.chaves, c.valor_chaves, "Chaves"))
    for i, valor in enumerate(dividir_centavos(c.saldo_base_pos, c.meses_pos)):
        agenda.append(Evento(vencimento(c.primeira_pos, i), valor, "Mensal final", i + 1))
    return sorted(agenda, key=lambda e: e.data)


def taxa_juros_construtora(c: Contrato, data: date, numero_legado: int = 0) -> Decimal:
    """Aproximação por meses: o mês do marco conta como primeiro mês completo.

    Sem marco informado, preserva a contagem por número da mensal final.
    O juro é simples; o prazo escolhido no banco não altera essa taxa.
    """
    meses=(max(0,distancia_meses(mes(c.data_habite_se),mes(data))+1)
           if c.data_habite_se is not None else numero_legado)
    return meses*c.juros_simples_pos_mensal


def validar_comparador(c: Contrato):
    """Escopo do produto: cem mensais finais, com juros simples."""
    c.validar()
    if c.meses_pos != PRAZO_CONSTRUTORA:
        raise ValueError("Este comparador atende contratos com exatamente 100 parcelas pós-chaves.")


def _incluir_despesas(linhas: tuple[Linha,...], despesas: tuple[DespesaProgramada,...]) -> tuple[Linha,...]:
    """Despesas de caixa não amortizam o imóvel nem integram o crédito automaticamente."""
    eventos=[(l.data,0,l) for l in linhas]+[(d.data,1,d) for d in despesas]
    resultado=[];saldo=ZERO
    for data,tipo,item in sorted(eventos,key=lambda e:(e[0],e[1])):
        if tipo==0:
            resultado.append(item);saldo=item.saldo_final
        else:
            resultado.append(Linha(data,"Custo paralelo / "+item.descricao,saldo,
                                   tarifas=item.valor,saldo_final=saldo))
    return tuple(resultado)


def contrato_exemplo() -> Contrato:
    """Dados de preço confirmados no contrato; habite-se é previsão mensal do usuário."""
    return Contrato(data_habite_se=date(2027,1,1),hipotese_quitacao="juros_decorridos",ordem_correcao="antes",
        valores_entrada=(Decimal("7413"),Decimal("7429"),Decimal("7428.54")),
        despesas_programadas=tuple(DespesaProgramada(vencimento(date(2025,8,8),i),Decimal("525"),"Registro") for i in range(20)))


def indices_exemplo() -> Indices:
    # Quadro M usa um mês; condições gerais divergem. Banco mantém hipótese anterior.
    return Indices(defasagem=1,defasagem_incc=1,defasagem_banco=2)


def _simular_fluxo_construtora(c: Contrato, indices: Indices,
                              apenas_pre: bool = False,
                              financiar_chaves: bool = False,
                              ate: date | None = None) -> Cenario:
    c.validar()
    indices.validar()
    por_mes = defaultdict(list)
    for evento in montar_agenda(c):
        if ate is not None and evento.data > ate:
            continue
        if financiar_chaves and evento.fase == "Chaves":
            continue  # o principal das chaves permanece em aberto para o banco
        por_mes[mes(evento.data)].append(evento)
    pago_ato = c.entrada if c.parcelas_entrada == 0 else ZERO
    base_restante = c.valor_imovel - pago_ato
    correcao_restante = ZERO
    linhas = [Linha(mes(c.assinatura), "Assinatura", c.valor_imovel, base=pago_ato,
                    saldo_final=base_restante)]
    # Um adicional pode vencer no próprio mês-base, mesmo sem mensais iniciais.
    # Não o descarte ao iniciar o fluxo no mês da primeira mensal.
    tem_evento_no_mes_base=any(mes(e.data)==mes(c.assinatura) for e in montar_agenda(c))
    mes_atual = mes(c.assinatura) if tem_evento_no_mes_base else somar_meses(c.assinatura, 1)
    fim = mes(ate if ate is not None else c.chaves if apenas_pre else c.fim)
    while mes_atual <= fim:
        eventos = por_mes.get(mes_atual) or [Evento(
            min(ate, date(mes_atual.year, mes_atual.month,
                 min(c.primeira_parcela.day, monthrange(mes_atual.year, mes_atual.month)[1])))
                 if ate is not None and mes_atual == mes(ate) else
            date(mes_atual.year, mes_atual.month,
                 min(c.primeira_parcela.day, monthrange(mes_atual.year, mes_atual.month)[1])),
            ZERO, "Carência")]
        # Convenção mensal: fecha INCC no mês do marco e encadeia IPCA a seguir.
        # Em M.1.2, a base IPCA é o índice do mês anterior ao habite-se.
        indice=("IPCA" if mes_atual>mes(c.data_habite_se) else "INCC") if c.data_habite_se else ("IPCA" if mes_atual>mes(c.chaves) else "INCC")
        taxa, origem, referencia = indices.obter(mes_atual, indice)
        aplicar = mes_atual >= mes(c.inicio_correcao)
        for posicao, evento in enumerate(eventos):
            inicial = base_restante + correcao_restante
            gerada = paga = ZERO
            if aplicar and c.ordem_correcao == "antes" and posicao == 0:
                gerada = dinheiro(inicial * taxa)
                correcao_restante += gerada
            base = evento.base
            if base > 0:
                paga = (correcao_restante if base == base_restante else
                        dinheiro(correcao_restante * base / base_restante))
                base_restante -= base
                correcao_restante -= paga
            taxa_juros=taxa_juros_construtora(c,evento.data,evento.numero if evento.fase=="Mensal final" else 0)
            juros = dinheiro((base+paga)*taxa_juros)
            inicio_seguro=mes(c.data_habite_se or c.primeira_pos)
            seguro=c.seguro_mensal_construtora if mes_atual>=inicio_seguro and posicao==0 else ZERO
            tarifas = (c.despesas_extras_pos if evento.data == c.primeira_inter else ZERO)
            linhas.append(Linha(
                evento.data, evento.fase, inicial, base, paga, gerada, juros, seguros=seguro,
                tarifas=tarifas, saldo_final=base_restante + correcao_restante,
                indice=indice if aplicar else "Sem correção", taxa_indice=taxa if aplicar else ZERO,
                origem=origem if aplicar else "Não aplicada", referencia_indice=referencia,
                numero=evento.numero,
                taxa_juros_aplicada=taxa_juros,
            ))
        # A correção incide uma única vez no mês, mesmo com mensal e chaves.
        if aplicar and c.ordem_correcao == "depois":
            gerada = dinheiro((base_restante + correcao_restante) * taxa)
            correcao_restante += gerada
            ultima = linhas[-1]
            linhas[-1] = replace(ultima, correcao_gerada=gerada,
                                 saldo_final=base_restante + correcao_restante)
        mes_atual = somar_meses(mes_atual, 1)
    if ate is None and not apenas_pre and (base_restante != 0 or correcao_restante != 0):
        raise ArithmeticError("O cronograma da construtora não quitou o saldo.")
    saldo_chaves = (linhas[-1].saldo_final if ate is not None else
                    [l.saldo_final for l in linhas if mes(l.data) == mes(c.chaves)][-1])
    despesas=tuple(d for d in c.despesas_programadas if ate is None and not apenas_pre or d.data<=(ate or c.chaves))
    return Cenario("Construtora", _incluir_despesas(tuple(linhas),despesas), saldo_chaves)


def simular_construtora(c: Contrato, indices: Indices) -> Cenario:
    return _simular_fluxo_construtora(c, indices)


@lru_cache(maxsize=1)
def ler_referencia() -> tuple[Mapping[str, Decimal], ...]:
    with io.StringIO(REFERENCIA_INTER_CSV, newline="") as f:
        return tuple({k: decimal(v) for k, v in row.items()} for row in csv.DictReader(f))


def seguro_inter(config: Inter, numero: int, saldo_corrigido: Decimal) -> Decimal:
    if config.seguro_modo == "fixo":
        return dinheiro(config.seguro_fixo)
    tabela = ler_referencia()
    posicao = min(numero, len(tabela)) - 1
    ref = tabela[posicao]
    saldo_ref = Decimal("350000") * (Decimal(240 - posicao) / 240)
    # DFI é uma hipótese ajustável. A parcela variável é inferida do PDF,
    # inclusive seus degraus ao longo do tempo, e aplicada ao novo saldo.
    taxa_mip_inferida = max(ZERO, ref["seguros"] - config.dfi_estimado) / saldo_ref
    return dinheiro(config.dfi_estimado + saldo_corrigido * taxa_mip_inferida)


def simular_sac(principal: Decimal, primeira: date, prazo: int,
                config: Inter, indices: Indices,
                principal_base: Decimal | None = None,
                deslocamento_seguro: int = 0) -> tuple[Linha, ...]:
    config.validar()
    indices.validar()
    if type(deslocamento_seguro) is not int or deslocamento_seguro < 0:
        raise ValueError("O deslocamento do perfil de seguro deve ser inteiro e não negativo.")
    principal = dinheiro(principal)
    if principal <= 0 or not 1 <= prazo <= 1000:
        raise ValueError("Principal ou prazo bancário inválido.")
    saldo = principal
    linhas = []
    bases = dividir_centavos(principal if principal_base is None else dinheiro(principal_base), prazo)
    for i in range(prazo):
        data = vencimento(primeira, i)
        inicial = saldo
        taxa, origem, referencia = indices.obter(data, "IPCA", banco=True)
        correcao = dinheiro(saldo * taxa)
        corrigido = saldo + correcao
        # SAC indexado: o saldo corrigido é dividido pelo prazo restante.
        # O IPCA integra a dívida; não é cobrado integralmente como taxa extra.
        amortizacao = corrigido if i == prazo - 1 else dinheiro(corrigido / (prazo - i))
        juros = dinheiro(corrigido * config.taxa_mensal)
        saldo = corrigido - amortizacao
        linhas.append(Linha(
            data, "Inter / SAC", inicial, bases[i], amortizacao - bases[i], correcao,
            juros, seguro_inter(config, i + 1 + deslocamento_seguro, corrigido), dinheiro(config.tarifa_mensal),
            saldo, "IPCA", taxa, origem, referencia, i + 1, config.taxa_mensal,
        ))
    if saldo != 0:
        raise ArithmeticError("O cronograma do Inter não quitou o saldo.")
    return tuple(linhas)


def comparar_legado(c: Contrato, banco: Inter, indices: Indices) -> dict[str, Cenario]:
    c.validar()
    banco.validar()
    if c.meses_pos != PRAZO_CONSTRUTORA:
        raise ValueError("O contrato da construtora tem 100 mensais finais. Altere somente o prazo do Inter.")
    if c.juros_simples_pos_mensal != Decimal("0.01"):
        raise ValueError("A regra do contrato da construtora é 1% por mês transcorrido sobre cada parcela.")
    if banco.entrada_compra >= c.valor_imovel:
        raise ValueError("A entrada do Inter desde a compra deve ser menor que o imóvel.")
    construtora = simular_construtora(c, indices)
    pre_inter = _simular_fluxo_construtora(c, indices, apenas_pre=True,
                                          financiar_chaves=banco.financiar_chaves)
    prefixo = pre_inter.linhas
    principal_chaves = dinheiro(prefixo[-1].saldo_final + banco.despesas_financiadas)
    chaves_base = c.valor_chaves if banco.financiar_chaves else ZERO
    base_pos_paga = sum((l.base for l in prefixo if l.fase == "Mensal final"), ZERO)
    saldo_base_restante = c.saldo_base_pos - base_pos_paga
    prazo_restante = sum(l.fase == "Mensal final" and mes(l.data) > mes(c.chaves)
                         for l in construtora.linhas)
    if prazo_restante < 1:
        raise ValueError("Não há mensais da construtora após o mês da transferência.")
    chaves_corrigidas = pre_inter.saldo_financiado - construtora.saldo_financiado
    def nas_chaves(prazo: int, nome: str) -> Cenario:
        return Cenario(
            nome, prefixo + simular_sac(
                principal_chaves, c.primeira_inter, prazo, banco, indices,
                principal_base=saldo_base_restante + chaves_base + banco.despesas_financiadas),
            principal_chaves, prazo, banco.despesas_financiadas, chaves_base, chaves_corrigidas,
        )
    primeira_compra = vencimento(c.primeira_parcela, -distancia_meses(somar_meses(c.assinatura, 1), c.primeira_parcela))
    principal_compra = dinheiro(c.valor_imovel - banco.entrada_compra + banco.despesas_financiadas)
    assinatura = Linha(mes(c.assinatura), "Entrada à vista / Inter", c.valor_imovel,
                        base=dinheiro(banco.entrada_compra), saldo_final=principal_compra)
    def desde_compra(prazo: int, nome: str) -> Cenario:
        return Cenario(
            nome, (assinatura,) + simular_sac(principal_compra, primeira_compra, prazo, banco, indices),
            principal_compra, prazo, banco.despesas_financiadas,
        )
    return {
        "construtora": construtora,
        "inter_chaves_referencia": nas_chaves(prazo_restante, f"Inter nas chaves · {prazo_restante} meses restantes"),
        "inter_chaves": nas_chaves(banco.prazo_meses, f"Inter nas chaves · {banco.prazo_meses} meses escolhidos"),
        "inter_compra_100": desde_compra(PRAZO_CONSTRUTORA, "Inter desde a compra · 100 meses"),
        "inter_compra": desde_compra(banco.prazo_meses, f"Inter desde a compra · {banco.prazo_meses} meses escolhidos"),
    }


@dataclass(frozen=True)
class EstadoDivida:
    data: date
    parcelas_finais_pagas: int
    base: Decimal
    correcao: Decimal
    linhas: tuple[Linha, ...]
    juros_decorridos: Decimal = ZERO

    @property
    def saldo(self) -> Decimal:
        return self.base + self.correcao + self.juros_decorridos

    @property
    def pago(self) -> Decimal:
        return sum((l.pagamento for l in self.linhas), ZERO)


@dataclass(frozen=True)
class RestricoesEstudo:
    primeira_parcela: int = 0
    limite_mensal_construtora: Decimal = ZERO
    financiamento_minimo: Decimal = ZERO

    def validar(self, c: Contrato):
        if type(self.primeira_parcela) is not int or not 0 <= self.primeira_parcela < c.meses_pos:
            raise ValueError("O início do estudo deve estar entre zero e a penúltima mensal final.")
        for valor in (self.limite_mensal_construtora, self.financiamento_minimo):
            if decimal(valor) < 0:
                raise ValueError("Os limites do estudo não podem ser negativos.")


def data_do_corte(c: Contrato, apos_parcela: int) -> date:
    if type(apos_parcela) is not int or not 0 <= apos_parcela <= c.meses_pos:
        raise ValueError("A transferência deve ocorrer antes da primeira ou após uma mensal final do contrato.")
    return vencimento(c.primeira_pos, apos_parcela - 1)


def estado_da_divida(c: Contrato, indices: Indices, apos_parcela: int) -> EstadoDivida:
    """Saldo no corte, sob uma hipótese explícita de liquidação.

    Pagamentos posteriores ao corte ficam na dívida, inclusive extras.
    Juros pagos são custo passado. A hipótese B também inclui k × taxa sobre
    mensais futuras corrigidas como juros já decorridos. Não antecipa índices
    ou juros de tempo ainda futuro nem presume uma fórmula contratual validada.
    """
    corte = data_do_corte(c, apos_parcela)
    fluxo = _simular_fluxo_construtora(c, indices, ate=corte)
    base = c.valor_imovel - fluxo.total_coluna("base")
    correcao = fluxo.total_coluna("correcao_gerada") - fluxo.total_coluna("correcao_paga")
    if base + correcao != fluxo.linhas[-1].saldo_final:
        raise ArithmeticError("A composição do saldo transferível não conciliou.")
    estado = EstadoDivida(corte, apos_parcela, base, correcao, fluxo.linhas)
    if c.hipotese_quitacao == "juros_decorridos":
        futuras = parcelas_atualizadas_no_corte(c, estado)
        base_corrigida_final = sum((r["Valor atualizado no corte (R$)"] for r in futuras
                                   if c.data_habite_se is not None or r["Tipo"] == "Mensal final"), ZERO)
        juros = dinheiro(base_corrigida_final * taxa_juros_construtora(c,corte,apos_parcela))
        estado = replace(estado, juros_decorridos=juros)
    return estado


def parcelas_atualizadas_no_corte(c: Contrato, estado: EstadoDivida) -> list[dict]:
    """Distribui a correção já devida e os juros decorridos da hipótese B.

    A última linha absorve centavos; a soma é exatamente o saldo do corte.
    Não aplica índices nem juros referentes a meses futuros.
    """
    futuras = [e for e in montar_agenda(c) if e.data > estado.data]
    if sum((e.base for e in futuras), ZERO) != estado.base:
        raise ArithmeticError("As parcelas futuras não correspondem ao principal remanescente.")
    linhas = []
    restante = estado.correcao
    for i, evento in enumerate(futuras):
        atribuida = (restante if i == len(futuras) - 1 else
                     dinheiro(estado.correcao * evento.base / estado.base) if estado.base else ZERO)
        restante -= atribuida
        linhas.append({"Vencimento": evento.data.isoformat(), "Tipo": evento.fase,
                       "Parcela-base (R$)": evento.base,
                       "Correção já acumulada (R$)": atribuida,
                       "Valor atualizado no corte (R$)": evento.base + atribuida,
                       "Juros decorridos na hipótese (R$)": ZERO})
    if estado.juros_decorridos:
        mensais = [r for r in linhas if c.data_habite_se is not None or r["Tipo"] == "Mensal final"]
        base_corrigida = sum((r["Valor atualizado no corte (R$)"] for r in mensais), ZERO)
        juros_restantes = estado.juros_decorridos
        for i, r in enumerate(mensais):
            juros = (juros_restantes if i == len(mensais)-1 else
                     dinheiro(estado.juros_decorridos * r["Valor atualizado no corte (R$)"] / base_corrigida))
            r["Juros decorridos na hipótese (R$)"] = juros
            r["Valor atualizado no corte (R$)"] += juros
            juros_restantes -= juros
    if sum((l["Valor atualizado no corte (R$)"] for l in linhas), ZERO) != estado.saldo:
        raise ArithmeticError("A soma das parcelas atualizadas não fechou no saldo.")
    return linhas


def _transferir_estado(c: Contrato, banco: Inter, indices: Indices,
                       estado: EstadoDivida, prazo: int, nome: str) -> Cenario:
    if estado.saldo <= 0:
        raise ValueError("Não há saldo positivo a transferir nesta data.")
    principal = dinheiro(estado.saldo + banco.despesas_financiadas)
    primeira = vencimento(c.primeira_pos, estado.parcelas_finais_pagas)
    credito = simular_sac(principal, primeira, prazo, banco, indices,
                          principal_base=estado.base + estado.juros_decorridos + banco.despesas_financiadas,
                          deslocamento_seguro=estado.parcelas_finais_pagas)
    futuras_despesas=tuple(d for d in c.despesas_programadas if d.data>estado.data)
    return Cenario(nome, _incluir_despesas(estado.linhas + credito,futuras_despesas), principal, prazo,
                    banco.despesas_financiadas, data_transferencia=estado.data,
                    base_transferida=estado.base, correcao_transferida=estado.correcao,
                    parcelas_finais_pagas=estado.parcelas_finais_pagas,
                    juros_quitacao_financiados=estado.juros_decorridos)


def simular_transferencia(c: Contrato, banco: Inter, indices: Indices,
                          apos_parcela: int, prazo: int | None = None) -> Cenario:
    c.validar(); banco.validar(); indices.validar()
    estado = estado_da_divida(c, indices, apos_parcela)
    prazo = banco.prazo_meses if prazo is None else prazo
    return _transferir_estado(c, banco, indices, estado, prazo,
                              f"Inter após {apos_parcela} mensais · {prazo} meses")


def comparar(c: Contrato, banco: Inter, indices: Indices) -> dict[str, Cenario]:
    """Comparação geral pelo momento escolhido, sem decisões específicas de chaves."""
    validar_comparador(c); banco.validar(); indices.validar()
    if not 0 <= banco.apos_parcela < c.meses_pos:
        raise ValueError("Escolha uma transferência anterior à quitação do contrato.")
    if banco.entrada_compra >= c.valor_imovel:
        raise ValueError("A entrada do exercício desde a compra deve ser menor que o imóvel.")
    estado = estado_da_divida(c, indices, banco.apos_parcela)
    referencia = c.meses_pos - banco.apos_parcela
    construtora = simular_construtora(c, indices)
    principal_compra = dinheiro(c.valor_imovel - banco.entrada_compra + banco.despesas_financiadas)
    primeira_compra = vencimento(c.primeira_parcela,
        -distancia_meses(somar_meses(c.assinatura, 1), c.primeira_parcela))
    entrada = Linha(mes(c.assinatura), "Entrada à vista / Inter", c.valor_imovel,
                    base=banco.entrada_compra, saldo_final=principal_compra)
    def compra(prazo):
        return Cenario(f"Inter desde a compra · {prazo} meses",
            _incluir_despesas((entrada,) + simular_sac(principal_compra, primeira_compra, prazo, banco, indices),c.despesas_programadas),
            principal_compra, prazo, banco.despesas_financiadas)
    return {
        "construtora": construtora,
        "inter_referencia": _transferir_estado(c,banco,indices,estado,referencia,
            f"Inter no mesmo prazo final · {referencia} meses"),
        "inter_escolhido": _transferir_estado(c,banco,indices,estado,banco.prazo_meses,
            f"Inter no prazo escolhido · {banco.prazo_meses} meses"),
        "inter_compra_referencia": compra(c.meses_pos),
        "inter_compra": compra(banco.prazo_meses),
    }


def _maior_mes_final(c: Contrato, linhas: tuple[Linha, ...],
                     depois_de: date | None = None) -> Decimal:
    mensal = defaultdict(lambda: ZERO)
    for l in linhas:
        if l.data >= c.primeira_pos and (depois_de is None or l.data > depois_de):
            mensal[mes(l.data)] += l.pagamento
    return max(mensal.values(), default=ZERO)


def estudar_momentos(c: Contrato, banco: Inter, indices: Indices,
                     restricoes: RestricoesEstudo | None = None) -> list[dict]:
    """Testa todos os cortes, dois critérios de prazo e manter a construtora.

    A menor soma é condicional à hipótese de quitação e às projeções. A opção
    de não transferir participa da comparação e nunca paga despesas do banco.
    """
    validar_comparador(c); banco.validar(); indices.validar()
    restricoes = restricoes or RestricoesEstudo()
    restricoes.validar(c)
    base = simular_construtora(c, indices)
    inicio_caixa = data_do_corte(c, restricoes.primeira_parcela)
    resultados = []
    for k in range(restricoes.primeira_parcela, c.meses_pos):
        estado = estado_da_divida(c, indices, k)
        maior_pre = _maior_mes_final(c, estado.linhas, inicio_caixa)
        for criterio, prazo in (("Mesmo término do contrato", c.meses_pos-k),
                                 ("Prazo bancário fixo", banco.prazo_meses)):
            cs = _transferir_estado(c,banco,indices,estado,prazo,
                                    f"Transferir após {k} mensais")
            banco_linhas = [l for l in cs.linhas if l.fase == "Inter / SAC"]
            motivos = []
            if restricoes.limite_mensal_construtora and maior_pre > restricoes.limite_mensal_construtora:
                motivos.append("Desembolso mensal anterior supera o limite")
            if restricoes.financiamento_minimo and cs.saldo_financiado < restricoes.financiamento_minimo:
                motivos.append("Crédito inferior ao mínimo informado")
            resultados.append({
                "criterio": criterio, "acao": "Transferir", "apos_parcela": k,
                "data_corte": estado.data.isoformat(),
                "primeira_inter": banco_linhas[0].data.isoformat(),
                "prazo_inter": prazo, "base_remanescente": estado.base,
                "correcao_acumulada": estado.correcao, "saldo_quitacao_estimado": estado.saldo,
                "hipotese_quitacao": c.hipotese_quitacao,
                "regime_juros":c.regime_juros,
                "custos_paralelos_futuros":sum((d.valor for d in c.despesas_programadas if d.data>estado.data),ZERO),
                "juros_decorridos_quitacao": estado.juros_decorridos,
                "despesas_financiadas": banco.despesas_financiadas,
                "principal_inter": cs.saldo_financiado, "pago_construtora": estado.pago,
                "total_banco": sum((l.pagamento for l in banco_linhas),ZERO),
                "total": cs.total, "economia_construtora": base.total-cs.total,
                "primeira_prestacao": banco_linhas[0].pagamento,
                "maior_mes_antes_transferir": maior_pre,
                "termino": cs.linhas[-1].data.isoformat(),
                "elegivel": not motivos, "restricao": "; ".join(motivos),
            })
    maior_base = _maior_mes_final(c, base.linhas, inicio_caixa)
    for criterio in ("Mesmo término do contrato", "Prazo bancário fixo"):
        elegivel = not restricoes.limite_mensal_construtora or maior_base <= restricoes.limite_mensal_construtora
        resultados.append({
            "criterio":criterio,"acao":"Manter construtora","apos_parcela":c.meses_pos,
            "data_corte":"", "primeira_inter":"", "prazo_inter":0,
            "base_remanescente":ZERO,"correcao_acumulada":ZERO,
            "hipotese_quitacao":c.hipotese_quitacao,"regime_juros":c.regime_juros,
            "custos_paralelos_futuros":ZERO,"juros_decorridos_quitacao":ZERO,
            "saldo_quitacao_estimado":ZERO,"despesas_financiadas":ZERO,
            "principal_inter":ZERO,"pago_construtora":base.total,"total_banco":ZERO,
            "total":base.total,"economia_construtora":ZERO,"primeira_prestacao":ZERO,
            "maior_mes_antes_transferir":maior_base,"termino":base.linhas[-1].data.isoformat(),
            "elegivel":bool(elegivel),
            "restricao":"" if elegivel else "Desembolso mensal supera o limite",
        })
    return resultados


def melhor_momento(linhas: list[dict], criterio: str) -> dict | None:
    candidatos = [r for r in linhas if r["criterio"]==criterio and r["elegivel"]]
    return min(candidatos,key=lambda r:(r["total"],r["acao"]!="Manter construtora",r["apos_parcela"]),default=None)


def resumo(c: Contrato, cenarios: Mapping[str, Cenario]) -> list[dict]:
    resultado = []
    for chave, cenario in cenarios.items():
        apos = [l for l in cenario.linhas if mes(l.data) > mes(c.chaves)]
        ate = [l for l in cenario.linhas if mes(l.data) <= mes(c.chaves)]
        parcelas_inter = [l for l in cenario.linhas if l.fase == "Inter / SAC"]
        resultado.append({
            "cenario": cenario.nome,
            "total": cenario.total,
            "acima_do_imovel": cenario.total - c.valor_imovel,
            "pago_ate_chaves": sum((l.pagamento for l in ate), ZERO),
            "pago_apos_chaves": sum((l.pagamento for l in apos), ZERO),
            "primeiro_mes_pos": sum((l.pagamento for l in apos if mes(l.data) == somar_meses(c.chaves, 1)), ZERO),
            "maior_mes": cenario.maior_mes,
            "juros": cenario.total_coluna("juros"),
            "correcao_paga": cenario.total_coluna("correcao_paga"),
            "seguros": cenario.total_coluna("seguros"),
            "tarifas": cenario.total_coluna("tarifas"),
            "despesas_financiadas": cenario.despesas_financiadas,
            "prazo_banco": cenario.parcelas_banco,
            "primeira_parcela_banco": parcelas_inter[0].pagamento if parcelas_inter else ZERO,
            "total_parcelas_banco": sum((l.pagamento for l in parcelas_inter), ZERO),
            "principal_banco": cenario.saldo_financiado if cenario.parcelas_banco else ZERO,
            "chaves_incorporadas_base": cenario.chaves_incorporadas_base,
            "chaves_incorporadas_corrigidas": cenario.chaves_incorporadas_corrigidas,
            "meses_pos": len({mes(l.data) for l in apos}),
            "termino": cenario.linhas[-1].data.isoformat(),
            "saldo_final": cenario.linhas[-1].saldo_final,
        })
    return resultado


def linhas_exportaveis(cenario: Cenario) -> list[dict]:
    return [{
        "Mês": l.data.isoformat()[:7], "Vencimento": l.data.isoformat(), "Fase": l.fase, "Número na fase": l.numero,
        "Pagamento (R$)": str(l.pagamento), "Saldo inicial (R$)": str(l.saldo_inicial),
        "Amortização base (R$)": str(l.base), "Correção paga (R$)": str(l.correcao_paga),
        "Juros (R$)": str(l.juros), "Seguros (R$)": str(l.seguros),
        "Tarifas (R$)": str(l.tarifas), "Correção gerada (R$)": str(l.correcao_gerada),
        "Saldo final (R$)": str(l.saldo_final), "Índice": l.indice,
        "Índice mensal (%)": str(l.taxa_indice * 100), "Origem do índice": l.origem,
        "Referência do índice": l.referencia_indice,
        "Juros aplicados (%)": str(l.taxa_juros_aplicada * 100),
    } for l in cenario.linhas]


def csv_brasileiro(registros: list[dict]) -> bytes:
    """CSV para Excel brasileiro: ;, vírgula decimal e BOM UTF-8."""
    if not registros:
        return b""
    destino = io.StringIO(newline="")
    escritor = csv.DictWriter(destino, fieldnames=list(registros[0]), delimiter=";")
    escritor.writeheader()
    for registro in registros:
        escritor.writerow({k: str(v).replace(".", ",") if isinstance(v, Decimal) or "(R$)" in k or "(%)" in k else v
                           for k, v in registro.items()})
    return destino.getvalue().encode("utf-8-sig")


def _parse_mes(texto: str) -> str:
    try:
        if len(texto) != 7:
            raise ValueError
        return datetime.strptime(texto, "%Y-%m").strftime("%Y-%m")
    except ValueError as exc:
        raise ValueError("O mês do índice deve estar no formato AAAA-MM.") from exc


def importar_indices(conteudo: bytes) -> dict[str, dict[str, Decimal]]:
    texto = conteudo.decode("utf-8-sig")
    if not texto.strip():
        raise ValueError("O CSV de índices está vazio.")
    delimitador = ";" if ";" in texto.splitlines()[0] else ","
    leitor = csv.DictReader(io.StringIO(texto), delimiter=delimitador)
    if not leitor.fieldnames or not {"mes", "incc_pct", "ipca_pct"}.issubset(leitor.fieldnames):
        raise ValueError("CSV de índices: use as colunas mes;incc_pct;ipca_pct.")
    resultado = {}
    for numero, linha in enumerate(leitor, 2):
        chave = _parse_mes((linha.get("mes") or "").strip())
        if chave in resultado:
            raise ValueError(f"Mês repetido no CSV: {chave}.")
        resultado[chave] = {}
        for coluna, indice in [("incc_pct", "INCC"), ("ipca_pct", "IPCA")]:
            texto_valor = (linha.get(coluna) or "").strip()
            if texto_valor:
                valor = decimal(texto_valor.replace(",", ".")) / 100
                if not -1 < valor <= 1:
                    raise ValueError(f"Índice fora da faixa na linha {numero}.")
                resultado[chave][indice] = valor
    return resultado


def carregar_configuracao(conteudo: bytes) -> tuple[Contrato, Inter, Indices]:
    """Reabre exclusivamente o formato JSON exportado pelo aplicativo, sem executar código."""
    try:
        dados = json.loads(conteudo)
        versao = dados.get("versao")
        if versao not in ("1.0", "2.0", "2.1", "3.0", "3.1", "4.0"):
            raise ValueError("Versão do arquivo de parâmetros não suportada.")
        dc = dict(dados["contrato"])
        if versao=="4.0" and dc.get("regime_juros","simples")!="simples":
            raise ValueError("O arquivo deve usar juros simples na construtora.")
        # Versões anteriores são adaptadas à regra simples pedida pelo usuário.
        dc["regime_juros"]="simples"
        dc.setdefault("despesas_extras_pos", "0")
        dc['seguro_mensal_construtora']=decimal(dc.get('seguro_mensal_construtora',0))
        dc['valores_entrada']=tuple(decimal(v) for v in dc.get('valores_entrada',()))
        dc['despesas_programadas']=tuple(DespesaProgramada(date.fromisoformat(d['data']),dinheiro(d['valor']),str(d['descricao'])) for d in dc.get('despesas_programadas',()))
        if dc.get('data_habite_se') is not None:dc['data_habite_se']=date.fromisoformat(dc['data_habite_se'])
        for campo in ("valor_imovel", "entrada", "total_pre", "juros_simples_pos_mensal", "despesas_extras_pos"):
            dc[campo] = decimal(dc[campo])
        for campo in ("assinatura", "primeira_parcela", "inicio_correcao"):
            dc[campo] = date.fromisoformat(dc[campo])
        extras = []
        for e in dc["extras"]:
            tipo = e.get("tipo", "extra")
            if versao == "1.0":
                descricao = str(e["descricao"]).lower()
                if "chaves" in descricao:
                    tipo = "chaves"
                elif "semestral" in descricao:
                    tipo = "semestral"
            extras.append(Extra(e["mes_pre"], dinheiro(e["valor"]), str(e["descricao"]), tipo))
        dc["extras"] = tuple(extras)
        prazo_antigo = dc["meses_pos"]
        if versao == "1.0":
            dc["meses_pos"] = PRAZO_CONSTRUTORA
            dc["juros_simples_pos_mensal"] = Decimal("0.01")
        if versao in ("1.0", "2.0"):
            # Arquivos antigos mantêm suas datas. Restaurar o contrato aplica
            # o calendário confirmado, sem sobrescrever configurações salvas.
            n = dc["parcelas_entrada"] + dc["meses_pre"]
            dc["data_chaves"] = (vencimento(dc["primeira_parcela"], n - 1)
                                  if n else mes(dc["assinatura"]))
        elif dc.get("data_chaves") is not None:
            dc["data_chaves"] = date.fromisoformat(dc["data_chaves"])
        c = Contrato(**dc)
        db = dict(dados["inter"])
        db.setdefault("prazo_meses", prazo_antigo if versao == "1.0" else 240)
        # A migração preserva a escolha de pagar chaves da versão anterior.
        # Novas simulações iniciam com financiar_chaves=True.
        db.setdefault("financiar_chaves", False if versao == "1.0" else True)
        db.setdefault("apos_parcela", sum(e.fase == "Mensal final" and mes(e.data) <= mes(c.chaves)
                                          for e in montar_agenda(c)) if versao in ("1.0","2.0","2.1") else 0)
        for campo in ("nominal_anual_pct", "despesas_financiadas", "tarifa_mensal", "dfi_estimado", "seguro_fixo", "entrada_compra"):
            db[campo] = decimal(db[campo])
        b = Inter(**db)
        di = dict(dados["indices"])
        for campo in ("incc_mensal", "ipca_mensal"):
            di[campo] = decimal(di[campo])
        di["historico"] = {chave: {k: decimal(v) for k, v in valores.items()}
                            for chave, valores in di["historico"].items()}
        indices = Indices(**di)
        validar_comparador(c)
        if db["apos_parcela"] >= c.meses_pos:
            raise ValueError("A transferência escolhida deve ser anterior à última mensal final.")
        b.validar()
        indices.validar()
        if b.entrada_compra >= c.valor_imovel:
            raise ValueError("Entrada do Inter maior ou igual ao preço do imóvel.")
        return c, b, indices
    except (KeyError, TypeError, AttributeError, json.JSONDecodeError) as exc:
        raise ValueError("Arquivo de parâmetros inválido. Use parametros.json exportado pelo aplicativo.") from exc


def baixar_indices_bcb(inicio: date, fim: date, serie_incc: int = 192,
                       hoje: date | None = None) -> dict[str, dict[str, Decimal]]:
    """Obtém só dados publicados. Não converte ausências em inflação zero."""
    if serie_incc not in (192, 7456):
        raise ValueError("Escolha a série INCC 192 ou 7456.")
    fim = min(mes(fim), mes(hoje or date.today()))
    inicio = mes(inicio)
    resultado: dict[str, dict[str, Decimal]] = {}
    if inicio > fim:
        return resultado
    for serie, nome in ((serie_incc, "INCC"), (433, "IPCA")):
        cursor = inicio
        while cursor <= fim:
            fim_bloco = min(fim, somar_meses(cursor, 119))
            parametros = urlencode({"formato": "json", "dataInicial": cursor.strftime("%d/%m/%Y"),
                                     "dataFinal": fim_bloco.strftime("%d/%m/%Y")})
            url = f"https://api.bcb.gov.br/dados/serie/bcdata.sgs.{serie}/dados?{parametros}"
            request = Request(url, headers={"User-Agent": "ComparadorImobiliario/1.0"})
            with urlopen(request, timeout=20) as resposta:
                dados = json.load(resposta)
            if not isinstance(dados, list):
                raise ValueError(f"Resposta inesperada do BCB para {nome}.")
            for item in dados:
                chave = datetime.strptime(item["data"], "%d/%m/%Y").strftime("%Y-%m")
                taxa = decimal(str(item["valor"]).replace(",", ".")) / 100
                if not -1 < taxa <= 1:
                    raise ValueError(f"Índice inválido na resposta BCB: {nome} / {chave}.")
                resultado.setdefault(chave, {})[nome] = taxa
            cursor = somar_meses(fim_bloco, 1)
    return resultado


# ARQUIVOS DE PARÂMETROS E RESULTADOS
def serializar(valor):
    if isinstance(valor, Decimal):
        return str(valor)
    if isinstance(valor, date):
        return valor.isoformat()
    raise TypeError(type(valor).__name__)


def parametros_json(c, b, ix, origem, restricoes=None):
    validar_comparador(c)
    contrato = asdict(c)
    contrato.pop("regime_juros", None)  # regra única: simples
    banco = asdict(b)
    banco.pop("financiar_chaves", None)
    dados = {
        "versao": "4.0",
        "contrato": contrato,
        "inter": banco,
        "indices": asdict(ix),
        "origem_indices": origem,
        "restricoes_estudo": asdict(restricoes or RestricoesEstudo()),
        "regra_modelo": "Construtora em 100 parcelas pós-chaves, juros simples; prazo bancário independente.",
    }
    return json.dumps(dados, ensure_ascii=False, indent=2, default=serializar).encode("utf-8")


def resumo_resultados(c, b, ix, cenarios):
    corte = estado_da_divida(c, ix, b.apos_parcela).data
    linhas = []
    for chave, cs in cenarios.items():
        banco = [l for l in cs.linhas if l.fase == "Inter / SAC"]
        anterior = sum((l.pagamento for l in cs.linhas if l.data <= corte), ZERO)
        linhas.append({
            "Cenário": cs.nome,
            "Total da compra (R$)": cs.total,
            "Pagamentos até o corte (R$)": anterior,
            "Pagamentos depois do corte (R$)": cs.total - anterior,
            "Acima do preço original (R$)": cs.total - c.valor_imovel,
            "Pagamentos fora do banco (R$)": sum((l.pagamento for l in cs.linhas if l.fase != "Inter / SAC"), ZERO),
            "Prestações bancárias (R$)": sum((l.pagamento for l in banco), ZERO),
            "Principal bancário (R$)": cs.saldo_financiado if banco else ZERO,
            "Base transferida (R$)": cs.base_transferida,
            "Correção transferida (R$)": cs.correcao_transferida,
            "Juros decorridos financiados (R$)": cs.juros_quitacao_financiados,
            "Mensais finais antes do banco": cs.parcelas_finais_pagas,
            "Meses no banco": cs.parcelas_banco,
            "Último desembolso": cs.linhas[-1].data.isoformat(),
        })
    return linhas


def pacote_resultados(c, b, ix, origem, cenarios, estudo=None, restricoes=None):
    destino = io.BytesIO()
    with zipfile.ZipFile(destino, "w", zipfile.ZIP_DEFLATED) as z:
        z.writestr("parametros.json", parametros_json(c, b, ix, origem, restricoes))
        for chave, cs in cenarios.items():
            z.writestr(chave + ".csv", csv_brasileiro(linhas_exportaveis(cs)))
        z.writestr("resumo.csv", csv_brasileiro(resumo_resultados(c, b, ix, cenarios)))
        estado = estado_da_divida(c, ix, b.apos_parcela)
        z.writestr("parcelas_atualizadas_no_corte.csv", csv_brasileiro(parcelas_atualizadas_no_corte(c, estado)))
        if estudo is not None:
            z.writestr("estudo_momentos.csv", csv_brasileiro(estudo))
    return destino.getvalue()


# INTERFACE STREAMLIT
TELAS = ["Dados", "Comparação", "Quando transferir", "Detalhes"]
CAMPOS = """valor_imovel entrada assinatura primeira forma_entrada n_entrada total_pre
meses_pre valor_adicional data_entrega inicio_correcao juros_construtora ordem
usar_habite habite_se incluir_juros seguro_construtora entrada_individual nominal
despesas tarifa prazo_inter apos_parcela dfi seguro_fixo seguro_modo entrada_inter
entrada_compra_diferente incc ipca defasagem defasagem_incc defasagem_banco piso
fonte_indices serie despesas_construtora inicio_estudo limite_mensal credito_minimo""".split()


def moeda_input(rotulo, chave, padrao=0, ajuda=None):
    valor = None if chave in st.session_state or padrao is None else float(padrao)
    return st.number_input(rotulo, min_value=0.0, value=valor, step=100.0,
                           format="%.2f", key=chave, help=ajuda)


def percentual(rotulo, chave, padrao=0, minimo=0.0):
    valor = None if chave in st.session_state or padrao is None else float(padrao)
    return st.number_input(rotulo, min_value=minimo, max_value=100.0, value=valor,
                           step=0.01, format="%.4f", key=chave)


def inteiro(rotulo, chave, padrao, minimo, maximo, ajuda=None):
    return st.number_input(rotulo, min_value=minimo, max_value=maximo, step=1,
        value=None if chave in st.session_state else padrao, key=chave, help=ajuda)


def data_input(rotulo, chave, padrao, ajuda=None):
    return st.date_input(rotulo, value=None if chave in st.session_state else padrao,
                         format="DD/MM/YYYY", key=chave, help=ajuda)


def assinatura_dados(c, b, ix):
    return parametros_json(c, b, ix, "Conferência de parâmetros")


def calcular(c, b, ix, origem, limites=None):
    validar_comparador(c)
    b.validar()
    ix.validar()
    limites = limites or RestricoesEstudo()
    limites.validar(c)
    st.session_state["resultado"] = {
        "contrato": c, "banco": b, "indices": ix, "origem": origem,
        "cenarios": comparar(c, b, ix), "limites": limites,
        "estudo": estudar_momentos(c, b, ix, limites),
        "assinatura": assinatura_dados(c, b, ix),
    }


def aplicar_configuracao(c, b, ix):
    valores = {
        "valor_imovel": float(c.valor_imovel), "entrada": float(c.entrada),
        "assinatura": c.assinatura, "primeira": c.primeira_parcela,
        "forma_entrada": "Parcelada" if c.parcelas_entrada else "À vista",
        "n_entrada": max(1, c.parcelas_entrada), "total_pre": float(c.total_pre),
        "meses_pre": c.meses_pre, "valor_adicional": float(c.valor_chaves),
        "data_entrega": c.chaves, "inicio_correcao": c.inicio_correcao,
        "juros_construtora": float(c.juros_simples_pos_mensal * 100),
        "ordem": "Antes dos pagamentos" if c.ordem_correcao == "antes" else "Após os pagamentos",
        "usar_habite": c.data_habite_se is not None,
        "habite_se": c.data_habite_se or mes(c.primeira_pos),
        "incluir_juros": c.hipotese_quitacao == "juros_decorridos",
        "seguro_construtora": float(c.seguro_mensal_construtora),
        "entrada_individual": bool(c.valores_entrada),
        "entrada_valores_importados": [{"Valor (R$)": float(v)} for v in c.valores_entrada],
        "extras_importados": [{"Mês": e.mes_pre, "Valor (R$)": float(e.valor), "Descrição": e.descricao}
                               for e in c.extras if e.tipo != "chaves"],
        "custos_importados": [{"Vencimento": d.data, "Valor (R$)": float(d.valor), "Descrição": d.descricao}
                               for d in c.despesas_programadas],
        "nominal": float(b.nominal_anual_pct), "despesas": float(b.despesas_financiadas),
        "tarifa": float(b.tarifa_mensal), "prazo_inter": b.prazo_meses,
        "apos_parcela": b.apos_parcela, "dfi": float(b.dfi_estimado),
        "seguro_fixo": float(b.seguro_fixo),
        "seguro_modo": "Perfil da proposta de referência" if b.seguro_modo == "perfil_pdf" else "Valor mensal informado",
        "entrada_inter": float(b.entrada_compra),
        "entrada_compra_diferente": b.entrada_compra != c.entrada,
        "incc": float(ix.incc_mensal * 100), "ipca": float(ix.ipca_mensal * 100),
        "defasagem": ix.defasagem,
        "defasagem_incc": ix.defasagem if ix.defasagem_incc is None else ix.defasagem_incc,
        "defasagem_banco": ix.defasagem if ix.defasagem_banco is None else ix.defasagem_banco,
        "piso": ix.piso_zero, "historico_importado": ix.historico,
        "fonte_indices": "Histórico salvo + projeções" if ix.historico else "Só projeções",
        "despesas_construtora": float(c.despesas_extras_pos),
        "inicio_estudo": 0, "limite_mensal": 0.0, "credito_minimo": 0.0,
        "config_versao": st.session_state.get("config_versao", 0) + 1,
    }
    st.session_state.update(valores)
    st.session_state.pop("resultado", None)
    st.session_state.pop("bc_cache", None)


def carregar_exemplo():
    c, b, ix = contrato_exemplo(), Inter(), indices_exemplo()
    aplicar_configuracao(c, b, ix)
    calcular(c, b, ix, "Dados de Wallace + projeções informadas")
    st.session_state.update(perfil="Wallace", tela="Comparação")


def novo_contrato():
    hoje = datetime.now(ZoneInfo("America/Sao_Paulo")).date()
    primeira = vencimento(date(hoje.year, hoje.month, 8), 1)
    c = Contrato(valor_imovel=ZERO, entrada=ZERO, parcelas_entrada=0,
        assinatura=mes(hoje), primeira_parcela=primeira, total_pre=ZERO,
        meses_pre=0, extras=(), inicio_correcao=mes(primeira),
        data_habite_se=mes(primeira), hipotese_quitacao="juros_decorridos",
        ordem_correcao="antes")
    b = Inter(entrada_compra=ZERO, despesas_financiadas=ZERO, tarifa_mensal=ZERO,
              seguro_modo="fixo", seguro_fixo=ZERO)
    aplicar_configuracao(c, b, Indices(ZERO, ZERO, 1))
    st.session_state.update(perfil="Outro contrato", tela="Dados", valor_imovel=None,
                            nominal=None, incc=None, ipca=None)


def navegar(tela):
    st.session_state["proxima_tela"] = tela
    st.rerun()


def reabrir_configuracao():
    with st.expander("Abrir parâmetros que você salvou"):
        arquivo = st.file_uploader("Selecione parametros.json", type="json", key="config_upload")
        if st.button("Abrir parâmetros", key="reabrir", disabled=arquivo is None):
            try:
                dados = json.loads(arquivo.getvalue())
                c, b, ix = carregar_configuracao(arquivo.getvalue())
                raw = dados.get("restricoes_estudo", {})
                limites = RestricoesEstudo(raw.get("primeira_parcela", 0),
                    decimal(raw.get("limite_mensal_construtora", 0)),
                    decimal(raw.get("financiamento_minimo", 0)))
                limites.validar(c)
                # Só altera a tela depois de validar o arquivo inteiro.
                aplicar_configuracao(c, b, ix)
                calcular(c, b, ix, dados.get("origem_indices", "Arquivo salvo"), limites)
                st.session_state.update(perfil="Arquivo salvo", inicio_estudo=limites.primeira_parcela,
                    limite_mensal=float(limites.limite_mensal_construtora),
                    credito_minimo=float(limites.financiamento_minimo))
                st.session_state["aviso_importacao"] = (
                    "Arquivo anterior adaptado para juros simples. Os valores e datas foram preservados."
                    if dados.get("contrato", {}).get("regime_juros", "simples") != "simples"
                    else "Parâmetros reabertos. Valores, datas e custos preservados.")
                navegar("Comparação")
            except (ValueError, TypeError, UnicodeError) as exc:
                st.error(str(exc))


def tabela_valores(linhas):
    return pd.DataFrame([{k: reais(v) if isinstance(v, Decimal) else v for k, v in r.items()} for r in linhas])


def editar_dados():
    st.subheader("Preencha seu contrato")
    st.caption("A construtora sempre tem 100 parcelas pós-chaves. Valores, taxas, datas e prazo do Inter são seus.")
    with st.container(border=True):
        st.markdown("**1 · Imóvel e calendário**")
        a, b = st.columns(2)
        with a:
            valor = moeda_input("Preço do imóvel (R$)", "valor_imovel", None)
            entrada = moeda_input("Entrada total (R$)", "entrada")
            assinatura = data_input("Mês do contrato", "assinatura", date.today(), "Só mês e ano são usados.")
        with b:
            primeira = data_input("Primeiro vencimento à construtora", "primeira", date.today())
            forma = st.selectbox("Pagamento da entrada", ["À vista", "Parcelada"], key="forma_entrada")
            nentrada = int(inteiro("Parcelas da entrada", "n_entrada", 1, 1, 120)) if forma == "Parcelada" else 0
            habite = data_input("Mês de início dos juros / habite-se", "habite_se", date.today(),
                                "Previsão ou mês efetivo. Não precisa coincidir com as chaves.")
    with st.container(border=True):
        st.markdown("**2 · Pagamentos antes das 100 parcelas**")
        a, b = st.columns(2)
        with a:
            total_pre = moeda_input("Total da fase inicial, incluindo reforços e chaves (R$)", "total_pre",
                                    ajuda="Exclua a entrada e os custos de registro. Os reforços abaixo já fazem parte deste total.")
            adicional = moeda_input("Parcela na entrega / chaves (R$)", "valor_adicional")
        with b:
            npre = int(inteiro("Meses da fase inicial, depois da entrada", "meses_pre", 0, 0, 240))
            entrega = data_input("Vencimento da parcela na entrega", "data_entrega", date.today()) if adicional else None
        st.caption("Se não houver fase inicial ou parcela na entrega, use zero. Entrada parcelada e fase inicial são sequenciais neste modelo.")
    with st.container(border=True):
        st.markdown("**3 · Juros, correção e proposta do Inter**")
        a, b = st.columns(2)
        with a:
            juros = percentual("Juros simples da construtora (% ao mês)", "juros_construtora", 1)
            incc = percentual("INCC projetado (% ao mês)", "incc", None, -99.0)
            ipca = percentual("IPCA projetado (% ao mês)", "ipca", None, -99.0)
        with b:
            prazo = int(inteiro("Prazo escolhido no Inter (meses)", "prazo_inter", 240, 1, 420))
            nominal = percentual("Taxa nominal do Inter (% ao ano)", "nominal", None)
            apos = int(inteiro("Transferir depois de quantas parcelas pós-chaves?", "apos_parcela", 0, 0, 99,
                               "0 = antes da primeira; 10 = pagar dez parcelas à construtora e transferir o saldo."))
        st.caption("Informe projeções mensais para a correção. Se quiser um cenário sem inflação, preencha zero. A taxa do Inter é a nominal anual da cotação.")
    extras, individuais = [], ()
    with st.expander("Reforços, semestrais e entrada detalhada"):
        st.caption("Os meses são contados na fase inicial, depois da entrada. Não some o mesmo reforço novamente ao total.")
        df = pd.DataFrame(st.session_state.get("extras_importados", []), columns=["Mês", "Valor (R$)", "Descrição"])
        df = df.astype({"Mês": "float64", "Valor (R$)": "float64"})
        editado = st.data_editor(df, num_rows="dynamic", hide_index=True, width="stretch",
            key=f"extras_{st.session_state.get('config_versao', 0)}",
            column_config={"Mês": st.column_config.NumberColumn(min_value=1, step=1),
                           "Valor (R$)": st.column_config.NumberColumn(min_value=0.0, format="%.2f")})
        st.session_state["extras_importados"] = editado.to_dict("records")
        for _, r in editado.iterrows():
            if pd.isna(r["Mês"]) or pd.isna(r["Valor (R$)"]) or float(r["Mês"]) != int(r["Mês"]):
                raise ValueError("Complete os reforços com mês inteiro e valor, ou remova a linha vazia.")
            extras.append(Extra(int(r["Mês"]), dinheiro(r["Valor (R$)"]), str(r["Descrição"])))
        manual = st.checkbox("Informar cada valor da entrada", key="entrada_individual") if nentrada else False
        if manual:
            df = pd.DataFrame(st.session_state.get("entrada_valores_importados", []), columns=["Valor (R$)"]).astype({"Valor (R$)": "float64"})
            ed = st.data_editor(df, num_rows="dynamic", hide_index=True, width="stretch",
                key=f"entrada_itens_{st.session_state.get('config_versao', 0)}")
            st.session_state["entrada_valores_importados"] = ed.to_dict("records")
            individuais = tuple(dinheiro(v) for v in ed["Valor (R$)"])
            st.caption("A quantidade e a soma devem coincidir com a entrada informada.")
    custos = []
    with st.expander("Seguros, taxas e custos de registro"):
        a, b = st.columns(2)
        with a:
            seguro_c = moeda_input("Seguro mensal da construtora (R$)", "seguro_construtora")
            despesas_c = moeda_input("Outra despesa à vista da construtora (R$)", "despesas_construtora")
            modo = st.selectbox("Seguro do Inter", ["Valor mensal informado", "Perfil da proposta de referência"], key="seguro_modo")
            if modo == "Valor mensal informado":
                fixo = moeda_input("Seguro mensal do Inter (R$)", "seguro_fixo")
                dfi = st.session_state.get("dfi", 0.0)
            else:
                dfi = moeda_input("Parte fixa estimada do seguro (R$)", "dfi")
                fixo = st.session_state.get("seguro_fixo", 0.0)
        with b:
            despesas = moeda_input("Despesas financiadas no Inter (R$)", "despesas")
            tarifa = moeda_input("Tarifa mensal do Inter (R$)", "tarifa")
            distinta = st.checkbox("Entrada diferente no exercício desde a compra", key="entrada_compra_diferente")
            compra = moeda_input("Entrada nesse exercício (R$)", "entrada_inter") if distinta else entrada
        st.caption("Use zero apenas para custos excluídos do cenário. O perfil de referência é uma estimativa dos dados de Wallace. Não há divisão presumida de seguro para outro contrato.")
        df = pd.DataFrame(st.session_state.get("custos_importados", []), columns=["Vencimento", "Valor (R$)", "Descrição"])
        df = df.astype({"Valor (R$)": "float64"})
        ed = st.data_editor(df, num_rows="dynamic", hide_index=True, width="stretch",
            key=f"custos_{st.session_state.get('config_versao', 0)}",
            column_config={"Vencimento": st.column_config.DateColumn(format="DD/MM/YYYY"),
                           "Valor (R$)": st.column_config.NumberColumn(min_value=0.0, format="%.2f")})
        st.session_state["custos_importados"] = ed.to_dict("records")
        for _, r in ed.iterrows():
            if pd.isna(r["Vencimento"]) or pd.isna(r["Valor (R$)"]):
                raise ValueError("Complete ou remova os custos sem data ou valor.")
            dia = r["Vencimento"].date() if isinstance(r["Vencimento"], pd.Timestamp) else r["Vencimento"]
            custos.append(DespesaProgramada(dia, dinheiro(r["Valor (R$)"]), str(r["Descrição"])))
        st.caption("Esses custos não amortizam o imóvel e continuam após o repasse. Confira se já estão nas despesas financiadas para evitar sobreposição.")
    with st.expander("Correção contratual e índices históricos"):
        a, b = st.columns(2)
        with a:
            inicio = data_input("Primeiro mês de correção", "inicio_correcao", date.today())
            ordem = st.selectbox("Correção mensal", ["Antes dos pagamentos", "Após os pagamentos"], key="ordem")
            usar_marco = st.checkbox("Contar juros desde o mês informado", key="usar_habite")
            incluir_juros = st.checkbox("Incluir juros já decorridos no saldo de quitação", key="incluir_juros")
        with b:
            lag_incc = int(inteiro("Defasagem INCC da construtora (meses)", "defasagem_incc", 1, 0, 12))
            lag_ipca = int(inteiro("Defasagem IPCA da construtora (meses)", "defasagem", 1, 0, 12))
            lag_banco = int(inteiro("Defasagem IPCA do banco (meses)", "defasagem_banco", 1, 0, 12))
            piso = st.checkbox("Limitar índices negativos a zero", key="piso")
        st.caption("O cálculo é mensal: o mês do marco conta como primeiro mês de juros; fecha-se INCC nele e usa-se IPCA nos seguintes. Sem marco, os juros seguem o número da mensal. Confira a regra de quitação no contrato.")
        opcoes = ["Só projeções", "CSV histórico + projeções", "Banco Central + projeções"]
        if st.session_state.get("historico_importado"):
            opcoes.append("Histórico salvo + projeções")
        fonte = st.radio("Fonte dos índices", opcoes, key="fonte_indices")
        historico, origem = {}, "Só projeções"
        if fonte == "Histórico salvo + projeções":
            historico = st.session_state["historico_importado"]
            origem = "Histórico salvo + projeções"
        elif fonte == "CSV histórico + projeções":
            st.download_button("Modelo de índices", "mes;incc_pct;ipca_pct\n2025-03;;\n".encode("utf-8-sig"), "modelo_indices.csv", key="modelo_indices")
            arquivo = st.file_uploader("Índices mensais em %", type="csv", key="indices_upload")
            if arquivo:
                historico, origem = importar_indices(arquivo.getvalue()), arquivo.name
            else:
                st.caption("Sem CSV carregado, o cálculo usa as projeções informadas.")
        elif fonte == "Banco Central + projeções":
            serie = st.selectbox("Série INCC", ["192 · INCC", "7456 · INCC-M"], key="serie")
            if st.button("Buscar índices publicados", key="buscar_bc"):
                if not assinatura or not primeira:
                    raise ValueError("Informe as datas antes de buscar os índices.")
                fim = somar_meses(primeira, nentrada + npre + max(100, prazo) + 99)
                chave = (assinatura, primeira, nentrada, npre, prazo, lag_incc, lag_ipca, lag_banco, serie)
                try:
                    dados = baixar_indices_bcb(somar_meses(assinatura, -max(lag_incc, lag_ipca, lag_banco)), fim, 192 if serie.startswith("192") else 7456)
                    st.session_state["bc_cache"] = (chave, dados)
                except Exception as exc:
                    st.session_state.pop("bc_cache", None)
                    st.error(f"Consulta não concluída: {exc}")
            chave = (assinatura, primeira, nentrada, npre, prazo, lag_incc, lag_ipca, lag_banco, serie)
            cache = st.session_state.get("bc_cache")
            if cache and cache[0] == chave:
                historico, origem = cache[1], "Banco Central + projeções"
                st.caption(f"{len(historico)} meses consultados. Lacunas e meses futuros usam as projeções.")
            else:
                st.caption("Busque os índices para aplicá-los. Enquanto isso, o cálculo usa as projeções.")
    obrigatorios = [("preço do imóvel", valor), ("taxa do Inter", nominal), ("INCC projetado", incc), ("IPCA projetado", ipca)]
    faltam = [nome for nome, v in obrigatorios if v is None]
    if faltam:
        raise ValueError("Preencha: " + ", ".join(faltam) + ".")
    valores = [entrada, total_pre, adicional, juros, seguro_c, despesas_c, despesas, tarifa, fixo, dfi, compra]
    if any(v is None for v in valores) or any(d is None for d in [assinatura, primeira, habite, inicio]):
        raise ValueError("Complete os campos vazios. Use zero nos custos que deseja excluir.")
    if adicional:
        extras.append(Extra(npre, dinheiro(adicional), "Parcela na entrega", "chaves"))
    c = Contrato(valor_imovel=dinheiro(valor), entrada=dinheiro(entrada), parcelas_entrada=nentrada,
        assinatura=mes(assinatura), primeira_parcela=primeira, total_pre=dinheiro(total_pre), meses_pre=npre,
        meses_pos=PRAZO_CONSTRUTORA, extras=tuple(extras), juros_simples_pos_mensal=decimal(juros) / 100,
        inicio_correcao=mes(inicio), ordem_correcao="antes" if ordem.startswith("Antes") else "depois",
        despesas_extras_pos=dinheiro(despesas_c), data_chaves=entrega,
        data_habite_se=mes(habite) if usar_marco else None,
        hipotese_quitacao="juros_decorridos" if incluir_juros else "principal_corrigido",
        valores_entrada=individuais, despesas_programadas=tuple(custos), seguro_mensal_construtora=dinheiro(seguro_c))
    b = Inter(nominal_anual_pct=decimal(nominal), despesas_financiadas=dinheiro(despesas), tarifa_mensal=dinheiro(tarifa),
        seguro_modo="fixo" if modo == "Valor mensal informado" else "perfil_pdf", seguro_fixo=dinheiro(fixo),
        dfi_estimado=dinheiro(dfi), entrada_compra=dinheiro(compra), prazo_meses=prazo, apos_parcela=apos)
    ix = Indices(decimal(incc) / 100, decimal(ipca) / 100, lag_ipca, historico, piso, lag_incc, lag_banco)
    return c, b, ix, origem


def tela_dados():
    erro, dados = None, None
    try:
        dados = editar_dados()
        c, b, ix, _ = dados
        validar_comparador(c)
        b.validar()
        ix.validar()
        st.info(f"Calendário: as 100 parcelas vão de {c.primeira_pos:%m/%Y} a {c.fim:%m/%Y}. Saldo-base dessa fase: {reais(c.saldo_base_pos)}.")
        atual = st.session_state.get("resultado")
        if atual and atual["assinatura"] != assinatura_dados(c, b, ix):
            st.session_state.pop("resultado", None)
    except (ValueError, ArithmeticError, TypeError) as exc:
        erro = str(exc)
        st.session_state.pop("resultado", None)
    if st.button("Calcular comparação", type="primary", key="calcular", width="stretch"):
        if erro:
            st.error(erro)
        else:
            calcular(*dados)
            navegar("Comparação")
    elif erro:
        st.caption(erro)
    else:
        st.caption("Depois de alterar os dados, clique em Calcular comparação para atualizar os resultados.")


def parcela_mensal_maxima(linhas, depois_de):
    por_mes = defaultdict(lambda: ZERO)
    for l in linhas:
        if l.data > depois_de:
            por_mes[mes(l.data)] += l.pagamento
    return max(por_mes.values(), default=ZERO)


def cartao_cenario(titulo, cs, corte, detalhe):
    with st.container(border=True):
        st.markdown(f"**{titulo}**")
        st.caption(detalhe)
        st.metric("Soma total da compra", reais(cs.total))
        st.write(f"Último desembolso: **{cs.linhas[-1].data:%m/%Y}**")
        st.write(f"Maior mês daqui em diante: **{reais(parcela_mensal_maxima(cs.linhas, corte))}**")
        banco = [l for l in cs.linhas if l.fase == "Inter / SAC"]
        if banco:
            st.write(f"Primeira prestação do banco: **{reais(banco[0].pagamento)}**")
        else:
            st.write("Juros simples e correção pelas regras informadas.")


def grafico_fluxos(cenarios, corte):
    registros = []
    for nome, cs in cenarios:
        por_mes = defaultdict(lambda: ZERO)
        for l in cs.linhas:
            if l.data > corte:
                por_mes[mes(l.data)] += l.pagamento
        for d, valor in sorted(por_mes.items()):
            registros.append({"Mês": pd.Timestamp(d), "Pagamento": float(valor), "Plano": nome})
    chart = alt.Chart(pd.DataFrame(registros)).mark_line(strokeWidth=2.5).encode(
        x=alt.X("Mês:T", title=None), y=alt.Y("Pagamento:Q", title="Pagamento mensal (R$)"),
        color=alt.Color("Plano:N", scale=alt.Scale(range=["#6654B0", "#248C89"]), legend=alt.Legend(orient="bottom")),
        tooltip=[alt.Tooltip("Mês:T", format="%m/%Y"), "Plano:N", alt.Tooltip("Pagamento:Q", format=",.2f")])
    st.altair_chart(chart.properties(height=290), width="stretch")


def notas_resultado(r):
    c, ix = r["contrato"], r["indices"]
    st.caption(f"Somas nominais com INCC de {ix.incc_mensal * 100:.4f}% e IPCA de {ix.ipca_mensal * 100:.4f}% ao mês. Incluem histórico simulado e valores futuros; não são CET nem valor presente.")
    if not c.seguro_mensal_construtora:
        st.caption("Seguro da construtora não informado: está excluído do total. Custos omitidos podem mudar a comparação.")


def tela_comparacao(r):
    c, b, ix, cenarios = (r[k] for k in ["contrato", "banco", "indices", "cenarios"])
    corte = estado_da_divida(c, ix, b.apos_parcela).data
    st.subheader("Quanto você pagaria em cada opção?")
    st.caption(f"Momento escolhido: depois de {b.apos_parcela} parcelas pós-chaves. Primeira bancária: {vencimento(c.primeira_pos, b.apos_parcela):%m/%Y}.")
    modo = st.segmented_control("Comparação", ["Mesmo término", "Prazo do Inter"], default="Mesmo término", key="modo_comparacao") or "Mesmo término"
    chave = "inter_referencia" if modo == "Mesmo término" else "inter_escolhido"
    banco, construtora = cenarios[chave], cenarios["construtora"]
    st.info(f"As duas opções terminam em {c.fim:%m/%Y}. Restam {100 - b.apos_parcela} mensais no contrato; o Inter usa esse mesmo prazo." if modo == "Mesmo término" else f"O Inter usa os {b.prazo_meses} meses escolhidos. A data final pode mudar; a construtora mantém seu contrato original de 100 parcelas.")
    a, d = st.columns(2)
    with a:
        cartao_cenario("Continuar na construtora", construtora, corte, "Contrato original: 100 parcelas pós-chaves")
    with d:
        cartao_cenario("Transferir o saldo para o Inter", banco, corte, f"{banco.parcelas_banco} prestações bancárias depois do repasse")
    diferenca = banco.total - construtora.total
    if diferenca > 0:
        st.success(f"A construtora tem a menor soma neste cenário. O Inter acrescenta {reais(diferenca)} ao total.")
    elif diferenca < 0:
        st.success(f"O Inter tem a menor soma neste cenário: {reais(-diferenca)} a menos que continuar na construtora.")
    else:
        st.info("As duas opções têm a mesma soma total neste cenário.")
    st.markdown("**O que entra nessa soma**")
    linhas = []
    for rotulo, cs in [("Construtora", construtora), ("Inter", banco)]:
        antes = sum((l.pagamento for l in cs.linhas if l.data <= corte), ZERO)
        linhas.append({"Plano": rotulo, "Até a data do repasse": reais(antes),
            "Depois dessa data": reais(cs.total - antes), "Total da compra": reais(cs.total),
            "Acima do preço original": reais(cs.total - c.valor_imovel)})
    st.dataframe(pd.DataFrame(linhas), hide_index=True, width="stretch")
    st.caption("O principal entregue pelo banco à construtora não é contado duas vezes. Registro e outras despesas separadas continuam nas datas informadas.")
    with st.expander("Ver pagamentos mês a mês"):
        grafico_fluxos([("Construtora", construtora), ("Inter", banco)], corte)
    notas_resultado(r)
    if st.button("Estudar o mês de transferência", key="ir_estudo"):
        navegar("Quando transferir")


def quadro_estudo(linhas):
    return pd.DataFrame([{"Opção": "Manter construtora" if x["acao"] == "Manter construtora" else f"Após {x['apos_parcela']} parcelas",
        "Meses no banco": x["prazo_inter"], "Total da compra": reais(x["total"]),
        "Valor financiado": reais(x["principal_inter"]), "Primeira bancária": reais(x["primeira_prestacao"]),
        "Dentro dos limites": "Sim" if x["elegivel"] else "Não", "Último desembolso": x["termino"]} for x in linhas])


def tela_estudo(r):
    c, b, ix = (r[k] for k in ["contrato", "banco", "indices"])
    st.subheader("Em qual mês a soma fica menor?")
    criterio = st.radio("Como comparar os prazos?", ["Mesmo término do contrato", "Prazo bancário fixo"],
        format_func=lambda x: "Terminar junto com a construtora" if x.startswith("Mesmo") else f"Usar sempre {b.prazo_meses} meses no Inter", key="criterio_estudo")
    st.caption("No primeiro critério, o prazo bancário diminui conforme você paga a construtora. No segundo, ele permanece igual e a data final muda.")
    with st.expander("Limites de caixa e de crédito"):
        inicio = int(inteiro("Parcelas pós-chaves já pagas", "inicio_estudo", 0, 0, 99))
        limite = moeda_input("Máximo mensal à construtora antes do repasse (R$)", "limite_mensal")
        minimo = moeda_input("Crédito mínimo aceito pelo banco (R$)", "credito_minimo")
        st.caption("Zero nos limites não aplica filtro. O máximo considera apenas pagamentos posteriores às parcelas já pagas. Não verifica sua capacidade de pagar o banco.")
    if limite is None or minimo is None:
        st.info("Preencha os limites, usando zero para não restringir.")
        return
    restr = RestricoesEstudo(inicio, dinheiro(limite), dinheiro(minimo))
    if asdict(r["limites"]) != asdict(restr):
        r["estudo"] = estudar_momentos(c, b, ix, restr)
        r["limites"] = restr
    linhas = [x for x in r["estudo"] if x["criterio"] == criterio]
    melhor = melhor_momento(r["estudo"], criterio)
    if melhor is None:
        st.warning("Nenhuma opção atende aos limites informados. Ajuste os limites para continuar o estudo.")
    else:
        momento = "Manter a construtora" if melhor["acao"] == "Manter construtora" else ("Antes da primeira parcela" if melhor["apos_parcela"] == 0 else f"Após a parcela {melhor['apos_parcela']}")
        with st.container(border=True):
            st.markdown(f"### {momento}")
            st.caption("Menor soma entre os meses e limites testados")
            a, d = st.columns(2)
            a.metric("Total estimado da compra", reais(melhor["total"]))
            d.metric("Redução frente à construtora", reais(melhor["economia_construtora"]))
            if melhor["acao"] == "Transferir":
                st.write(f"O banco começaria em **{date.fromisoformat(melhor['primeira_inter']):%m/%Y}**, financiando **{reais(melhor['principal_inter'])}** em **{melhor['prazo_inter']} meses**.")
                st.write(f"Antes desse repasse, o maior mês na fase final exigiria **{reais(melhor['maior_mes_antes_transferir'])}**, incluindo adicionais.")
        st.caption("Esse é o mínimo do modelo, condicionado às projeções, à quitação e ao crédito disponível. Uma soma menor pode exigir parcelas maiores ou pagar reforços antes.")
    dados = pd.DataFrame([{"Parcelas pagas": x["apos_parcela"], "Total": float(x["total"]),
        "Dentro dos limites": x["elegivel"], "Valor financiado": float(x["principal_inter"])}
        for x in linhas if x["acao"] == "Transferir"])
    base = next(x["total"] for x in linhas if x["acao"] == "Manter construtora")
    curva = alt.Chart(dados).mark_line(color="#6654B0", strokeWidth=2.5).encode(
        x=alt.X("Parcelas pagas:Q", title="Parcelas pagas à construtora antes de transferir"),
        y=alt.Y("Total:Q", title="Soma total até quitar (R$)", scale=alt.Scale(zero=False)),
        tooltip=["Parcelas pagas:Q", alt.Tooltip("Total:Q", format=",.2f"), alt.Tooltip("Valor financiado:Q", format=",.2f"), "Dentro dos limites:N"])
    pontos = alt.Chart(dados).mark_point(size=25).encode(x="Parcelas pagas:Q", y="Total:Q",
        color=alt.Color("Dentro dos limites:N", scale=alt.Scale(domain=[True, False], range=["#248C89", "#D0D0DA"]), legend=alt.Legend(orient="bottom")))
    referencia = alt.Chart(pd.DataFrame({"Total base": [float(base)]})).mark_rule(color="#D58435", strokeDash=[5, 5]).encode(y="Total base:Q")
    st.altair_chart((curva + pontos + referencia).properties(height=300), width="stretch")
    st.caption("A linha tracejada representa continuar na construtora. Os pontos cinza ficam fora dos limites de caixa ou crédito.")
    melhores = sorted([x for x in linhas if x["elegivel"]], key=lambda x: x["total"])[:5]
    if melhores:
        st.markdown("**As cinco menores somas dentro dos limites**")
        st.dataframe(quadro_estudo(melhores), hide_index=True, width="stretch")
    with st.expander("Conferir todos os meses"):
        st.dataframe(quadro_estudo(linhas), hide_index=True, width="stretch", height=380)
    st.download_button("Baixar estudo em CSV", csv_brasileiro(linhas), "estudo_transferencia.csv", key="baixar_estudo")
    notas_resultado(r)


def tela_detalhes(r):
    c, b, ix = (r[k] for k in ["contrato", "banco", "indices"])
    st.subheader("Saldo, parcelas e arquivos")
    e = estado_da_divida(c, ix, b.apos_parcela)
    st.caption(f"Composição estimada em {e.data:%d/%m/%Y}, depois de {b.apos_parcela} parcelas pós-chaves.")
    componentes = [
        {"Componente": "Principal ainda não amortizado", "Valor": e.base},
        {"Componente": "Correção acumulada e ainda não paga", "Valor": e.correcao},
        {"Componente": "Juros decorridos na quitação", "Valor": e.juros_decorridos},
        {"Componente": "Saldo para quitar a construtora", "Valor": e.saldo},
        {"Componente": "Despesas financiadas", "Valor": b.despesas_financiadas},
        {"Componente": "Valor financiado no Inter", "Valor": e.saldo + b.despesas_financiadas},
    ]
    st.dataframe(tabela_valores(componentes), hide_index=True, width="stretch")
    st.caption("A correção já distribuída nas parcelas futuras permanece na dívida. Custos separados não entram automaticamente no crédito. Confira o saldo oficial de quitação.")
    with st.expander("Ver parcelas futuras atualizadas até o corte"):
        st.dataframe(tabela_valores(parcelas_atualizadas_no_corte(c, e)), hide_index=True, width="stretch", height=360)
    chave = st.selectbox("Cronograma detalhado", list(r["cenarios"]), format_func=lambda x: r["cenarios"][x].nome, key="cenario_tabela")
    with st.expander("Abrir cronograma"):
        st.dataframe(pd.DataFrame(linhas_exportaveis(r["cenarios"][chave])), hide_index=True, width="stretch", height=380)
    with st.expander("Exercício adicional: financiar desde a compra"):
        st.caption("Crédito integral no começo, com entrada à vista. Não simula liberação durante a obra nem confirma que o produto esteja disponível.")
        st.dataframe(pd.DataFrame([{"Plano": r["cenarios"][k].nome, "Total": reais(r["cenarios"][k].total),
            "Meses no banco": r["cenarios"][k].parcelas_banco} for k in ["construtora", "inter_compra_referencia", "inter_compra"]]), hide_index=True, width="stretch")
    a, d = st.columns(2)
    with a:
        st.download_button("Salvar meus parâmetros", parametros_json(c, b, ix, r["origem"], r["limites"]),
                           "parametros.json", "application/json", key="salvar_parametros", width="stretch")
    with d:
        st.download_button("Baixar resultados completos", pacote_resultados(c, b, ix, r["origem"], r["cenarios"], r["estudo"], r["limites"]),
                           "resultados_financiamento.zip", "application/zip", key="baixar_resultados", width="stretch")
    st.caption("O JSON reabre seus valores, datas, custos e limites. Os dados de Wallace continuam disponíveis no botão de carregamento.")
    with st.expander("Proposta original usada como referência de Wallace"):
        ref = ler_referencia()
        st.write(f"Soma das 240 prestações: **{reais(sum((x['prestacao_total'] for x in ref), ZERO))}**, sem IPCA futuro.")
        st.caption("Essa proposta é uma referência específica. A comparação principal usa seus próprios parâmetros e o saldo recalculado.")
        st.download_button("Baixar linhas da proposta original", REFERENCIA_INTER_CSV.encode("utf-8"), "inter_referencia.csv", key="baixar_ref")


def main():
    st.set_page_config(page_title="Construtora × Inter · 100 parcelas", page_icon="🏠", layout="wide")
    st.markdown("""<style>
    [data-testid="stBaseButton-primary"]{background-color:#6951AE;border-color:#6951AE;color:white}
    .block-container{max-width:1120px;padding-top:2rem;padding-bottom:3rem}
    h1{letter-spacing:-.04em!important;font-size:2.5rem!important}
    h2,h3{letter-spacing:-.02em!important}
    [data-testid="stMetricValue"]{font-size:1.85rem!important;letter-spacing:-.04em}
    [data-testid="stCaptionContainer"]{color:#6B687C}
    [data-testid="stExpander"]{border-radius:12px}
    div[data-testid="stVerticalBlockBorderWrapper"]{border-radius:16px}
    @media(max-width:650px){
      .block-container{padding-top:1rem;padding-left:1rem;padding-right:1rem}
      h1{font-size:2rem!important}
      [data-testid="stMetricValue"]{font-size:1.65rem!important}
      [data-testid="stHorizontalBlock"]{flex-wrap:wrap}
      [data-testid="stHorizontalBlock"]>[data-testid="stColumn"]{width:100%;min-width:100%;flex:1 1 100%}
    }
    </style>""", unsafe_allow_html=True)
    for chave in CAMPOS:
        if chave in st.session_state:
            st.session_state[chave] = st.session_state[chave]
    if "proxima_tela" in st.session_state:
        st.session_state["tela"] = st.session_state.pop("proxima_tela")
    st.title("Construtora × Inter")
    st.write("100 parcelas na construtora. Prazo do banco à sua escolha.")
    a, b = st.columns(2)
    a.button("Carregar dados de Wallace", key="exemplo", on_click=carregar_exemplo, type="primary", width="stretch")
    b.button("Novo contrato", key="novo", on_click=novo_contrato, width="stretch")
    reabrir_configuracao()
    if not st.session_state.get("perfil"):
        st.markdown("### Compare o custo e encontre um momento para transferir")
        st.write("Carregue os dados de Wallace com um clique ou comece com os valores do seu contrato.")
        for titulo, texto in [
            ("Soma completa", "Veja pagamentos anteriores, valores futuros e quanto o total supera o preço original."),
            ("Prazos compreensíveis", "Compare com o mesmo término ou com o prazo que pretende usar no Inter."),
            ("Estudo mês a mês", "Teste os 100 momentos e limite os pagamentos que cabem no seu caixa."),
        ]:
            with st.container(border=True):
                st.markdown(f"**{titulo}**")
                st.caption(texto)
        st.caption("Modelo para contratos com 100 parcelas pós-chaves e juros simples. Outras pessoas podem informar seus próprios valores, datas, índices e custos.")
        return
    st.caption(f"Dados em uso: {st.session_state['perfil']} · Construtora com 100 parcelas pós-chaves e juros simples")
    if st.session_state.get("aviso_importacao"):
        st.info(st.session_state.pop("aviso_importacao"))
    tela = st.segmented_control("Seções", TELAS, default=None if "tela" in st.session_state else "Dados", key="tela", label_visibility="collapsed") or "Dados"
    if tela == "Dados":
        tela_dados()
        return
    r = st.session_state.get("resultado")
    if r is None:
        st.info("Calcule a comparação na seção Dados para ver resultados atualizados.")
        if st.button("Ir para os dados", key="ir_dados"):
            navegar("Dados")
        return
    if tela == "Comparação":
        tela_comparacao(r)
    elif tela == "Quando transferir":
        tela_estudo(r)
    else:
        tela_detalhes(r)


if __name__ == "__main__":
    main()
