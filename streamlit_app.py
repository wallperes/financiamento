"""Construtora × Bancos — versão 7.0, arquivo único.

Compara o financiamento direto com a construtora (cem mensais pós-chaves, juros simples,
INCC/IPCA) com QUALQUER banco. Nenhum banco é o centro da comparação: cada linha da tabela de
bancos traz a taxa pesquisada (com fonte, data e se é nominal ou efetiva) e a forma de operar
(SAC ou Price, indexador TR/IPCA, cota máxima, prazo máximo). As telas são:

    1. Meu contrato        contrato com a construtora e projeção dos índices
    2. Comparar bancos     ranking da construtora contra todos os bancos, com alertas
    3. Detalhar um banco   construtora × o banco escolhido, lado a lado
    4. Parcelas futuras    mês a mês, com a composição de cada parcela
    5. Quando transferir   o melhor mês de repasse para o banco escolhido

Executar com o Python já instalado no computador (sem ambiente virtual):
    python -m pip install "streamlit>=1.49,<2" "pandas>=2.2,<4" "altair>=5,<7" "xlsxwriter>=3.2,<4"
    python -m streamlit run streamlit_app.py

Tudo está neste arquivo: o exemplo de Wallace, o histórico de INCC, IPCA e TR do Banco Central
(o aplicativo não consulta a internet ao rodar; a busca no BCB é opcional, por botão), as
médias geométricas já calculadas, as taxas e regras de cada banco e a referência de seguro.

O que o cálculo considera: mesmo saldo de quitação para todos os bancos; sistema, indexador,
cota e custos de cada um; complemento à vista quando a cota não cobre o saldo; verificação
de renda (30%), idade (80 anos e 6 meses) e exigências do MCMV; soma nominal e valor presente.
O que é aproximado: taxas mínimas anunciadas (não a sua proposta), seguro igual para todos os
bancos, sem ITBI/registro salvo se informados. É uma estimativa para decidir com mais
informação; não substitui a simulação oficial e o CET de cada banco.

Arquivos parametros.json das versões 1.0 a 6.0 continuam abrindo, com os mesmos totais.
A cor de destaque roxa é aplicada pelo próprio arquivo; não é preciso config.toml.
"""
from __future__ import annotations


import csv
import html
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
import xlsxwriter
import xlsxwriter.utility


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


# ÍNDICES DO BANCO CENTRAL INCORPORADOS — o aplicativo não consulta a API ao rodar
# Fonte: BCB/SGS, séries 192 (INCC-DI), 433 (IPCA) e 226 (TR; taxa do período iniciado
# no dia 1º de cada mês, a mesma informação da série mensal 7811). Consulta: 22/12/2026.
# Valores em % ao mês, um por mês, a partir de janeiro/2016. Para atualizar, substitua os
# textos abaixo (ou use, na interface, a opção de buscar no Banco Central sob demanda).
HISTORICO_BCB_CONSULTA = "22/12/2026"
HISTORICO_BCB_INICIO = (2016, 1)
HISTORICO_BCB_ULTIMO = {"INCC": "nov/2026", "IPCA": "nov/2026", "TR": "dez/2026"}
HISTORICO_BCB_TEXTO = {
    "IPCA": """1.27 0.90 0.43 0.61 0.78 0.35 0.52 0.44 0.08 0.26 0.18 0.30
0.38 0.33 0.25 0.14 0.31 -0.23 0.24 0.19 0.16 0.42 0.28 0.44
0.29 0.32 0.09 0.22 0.40 1.26 0.33 -0.09 0.48 0.45 -0.21 0.15
0.32 0.43 0.75 0.57 0.13 0.01 0.19 0.11 -0.04 0.10 0.51 1.15
0.21 0.25 0.07 -0.31 -0.38 0.26 0.36 0.24 0.64 0.86 0.89 1.35
0.25 0.86 0.93 0.31 0.83 0.53 0.96 0.87 1.16 1.25 0.95 0.73
0.54 1.01 1.62 1.06 0.47 0.67 -0.68 -0.36 -0.29 0.59 0.41 0.62
0.53 0.84 0.71 0.61 0.23 -0.08 0.12 0.23 0.26 0.24 0.28 0.56
0.42 0.83 0.16 0.38 0.46 0.21 0.38 -0.02 0.44 0.56 0.39 0.52
0.16 1.31 0.56 0.43 0.26 0.24 0.26 -0.11 0.48 0.09 0.18 0.33
0.33 0.70 0.88 0.67 0.58 0.16 0.07 -0.32 0.82 0.14 0.36""",
    "INCC": """0.39 0.54 0.64 0.55 0.08 1.93 0.49 0.29 0.33 0.21 0.16 0.34
0.41 0.65 0.16 -0.02 0.63 0.93 0.30 0.36 0.06 0.31 0.31 0.07
0.31 0.13 0.24 0.29 0.23 0.97 0.61 0.15 0.23 0.35 0.13 0.13
0.49 0.09 0.31 0.38 0.03 0.88 0.58 0.42 0.46 0.18 0.04 0.21
0.38 0.33 0.26 0.22 0.20 0.34 1.17 0.72 1.16 1.73 1.28 0.70
0.89 1.89 1.30 0.90 2.22 2.16 0.85 0.46 0.51 0.86 0.67 0.35
0.71 0.38 0.86 0.95 2.28 2.14 0.86 0.09 0.09 0.12 0.36 0.09
0.46 0.05 0.30 0.14 0.59 0.71 0.10 0.17 0.34 0.20 0.07 0.31
0.27 0.13 0.28 0.52 0.86 0.71 0.72 0.70 0.58 0.68 0.40 0.50
0.83 0.40 0.39 0.52 0.58 0.69 0.91 0.52 0.17 0.30 0.27 0.21
0.72 0.28 0.54 1.00 0.88 0.78 0.61 0.66 0.22 0.37 0.19""",
    "TR": """0.1320 0.0957 0.2168 0.1304 0.1533 0.2043 0.1621 0.2545 0.1575 0.1601 0.1428 0.1849
0.1700 0.0302 0.1519 0.0000 0.0764 0.0536 0.0623 0.0509 0.0000 0.0000 0.0000 0.0000
0.0000 0.0000 0.0000 0.0000 0.0000 0.0000 0.0000 0.0000 0.0000 0.0000 0.0000 0.0000
0.0000 0.0000 0.0000 0.0000 0.0000 0.0000 0.0000 0.0000 0.0000 0.0000 0.0000 0.0000
0.0000 0.0000 0.0000 0.0000 0.0000 0.0000 0.0000 0.0000 0.0000 0.0000 0.0000 0.0000
0.0000 0.0000 0.0000 0.0000 0.0000 0.0000 0.0000 0.0000 0.0000 0.0000 0.0000 0.0488
0.0605 0.0000 0.0971 0.0555 0.1663 0.1484 0.1631 0.2409 0.1805 0.1494 0.1507 0.2072
0.2081 0.0830 0.2392 0.0821 0.2147 0.1799 0.1581 0.2160 0.1130 0.1056 0.0775 0.0690
0.0875 0.0079 0.0331 0.1023 0.0870 0.0365 0.0739 0.0707 0.0675 0.0977 0.0649 0.0822
0.1690 0.1324 0.1092 0.1689 0.1712 0.1699 0.1758 0.1722 0.1742 0.1758 0.1634 0.1742
0.1718 0.1207 0.1735 0.1679 0.1687 0.1709 0.1729 0.1693 0.1690 0.1616 0.1196 0.1705""",
}

# MÉDIAS GEOMÉTRICAS MENSAIS — calculadas previamente sobre o histórico acima, em % ao mês.
# Cada janela usa os N últimos meses PUBLICADOS de cada série (até nov/2026 para INCC e
# IPCA; até dez/2026 para a TR). Meses ainda não publicados ficaram fora do cálculo; não
# foram tratados como zero. Fórmula: (∏(1 + taxa_i)) ** (1/N) − 1.
MEDIAS_BCB = {
    12: {"INCC": "0.5380", "IPCA": "0.3928", "TR": "0.1614"},
    24: {"INCC": "0.5222", "IPCA": "0.3786", "TR": "0.1622"},
    36: {"INCC": "0.5192", "IPCA": "0.3848", "TR": "0.1306"},
    48: {"INCC": "0.4563", "IPCA": "0.3842", "TR": "0.1344"},
    60: {"INCC": "0.5177", "IPCA": "0.4031", "TR": "0.1345"},
    120: {"INCC": "0.5378", "IPCA": "0.4051", "TR": "0.0726"},
}
# Padrões da versão 5.1 (médias informadas antes desta revisão); a TR não existia nela.
MEDIAS_V51 = {"INCC": "0.5446", "IPCA": "0.4669", "TR": MEDIAS_BCB[36]["TR"]}
JANELAS_MEDIAS = {
    "Média de 36 meses (recomendada)": 36,
    "Média de 48 meses": 48,
    "Média de 10 anos": 120,
    "Padrão da versão 5.1": "v51",
    "Personalizado": None,
}
JANELA_PADRAO = "Média de 36 meses (recomendada)"
AVALIACAO_MEDIAS = """
**IPCA — a média recente é estável.** As janelas de 12 a 48 meses ficam todas entre 0,38% e 0,39% ao mês
(4,6% a 4,8% ao ano); 36 e 48 meses praticamente coincidem. A média de 10 anos é um pouco maior (0,41% ao mês,
5,0% ao ano) porque inclui 2021, quando o IPCA fechou em 10,06%. O padrão da versão 5.1 (0,4669% ao mês,
5,75% ao ano) está acima de todas as janelas recentes e fica próximo da média de 7 anos (0,46%), dominada por 2021–2022.

**INCC — a janela de 48 meses subestima.** Ela dá 0,456% ao mês (5,6% ao ano) porque inclui todo o ano de 2023
(3,49%, o menor da década) e já não alcança a alta de 2022. As janelas de 24, 36 e 60 meses e a de 10 anos
convergem em 0,52% a 0,54% ao mês (6,4% a 6,7% ao ano), e os anos de 2024 a 2026 rodaram entre 5,9% e 6,5%.
Por isso a média de 36 meses (0,519% ao mês) representa melhor o INCC do que a de 48.

**TR — depende do patamar da Selic.** As médias de 36 e 48 meses (0,131% e 0,134% ao mês, cerca de 1,6% ao ano)
refletem o período de juros altos. A TR ficou zerada de setembro/2017 a novembro/2021, o que derruba a média de
10 anos para 0,073% ao mês (0,9% ao ano); nos últimos 24 meses ela rodou em 0,162% ao mês (2,0% ao ano).
Para um financiamento de 20 anos ou mais, a média de 36 meses é um meio-termo: pode ficar acima da realidade
se a Selic cair de forma duradoura e abaixo dela nos primeiros anos, enquanto os juros seguirem altos.

**Leitura geral.** As médias de 36 meses descrevem bem o regime atual dos três índices. Nenhuma média de 3 ou
4 anos captura choques como o de 2020–2022 (INCC de 13,84% e IPCA de 10,06% em 2021): para testar um cenário
adverso, use a média de 10 anos ou digite valores próprios.
"""

# TAXAS DOS BANCOS — pesquisa feita em 22/12/2026. Todas são taxas mínimas ("a partir de");
# a taxa de cada proposta depende de renda, relacionamento, prazo e idade.
TAXAS_BANCOS_PESQUISA = "22/12/2026"
# Cada linha traz a TAXA (com fonte e data) e COMO O BANCO OPERA: sistema de amortização,
# cota máxima sobre a avaliação, prazo máximo. "confirmado" indica se a forma de operar veio
# de página do próprio banco ou de norma; quando não, a interface avisa.
TAXAS_BANCOS = (
    {"nome": "Caixa · MCMV Faixa 4", "indexador": "TR", "taxa": "10.00", "tipo": "nominal",
     "referencia": "Regra vigente em dez/2026 (Portaria MCID 333/2026)",
     "observacao": "Linha Classe Média do Minha Casa, Minha Vida: taxa NOMINAL de 10% a.a. + TR, a mesma para "
                   "quem tem ou não conta no FGTS (o desconto de cotista só existe nas Faixas 1 a 3). Em 17/12/2026 o "
                   "Conselho Curador do FGTS aprovou 9% a.a. para renda de até R$ 11,6 mil a partir de 2027; a portaria ainda não saiu.",
     "fontes": (("Caixa informa taxa nominal de 10% a.a. (MaisHM, dez/2026)", "https://maishm.com.br/blog/faixas-do-minha-casa-minha-vida/"),
                ("Ministério das Cidades: taxa nominal de 10% a.a. (Portas, out/2026)", "https://portas.com.br/noticias/caixa-nao-preve-mcmv-para-renda-de-ate-r-21-mil-no-curto-prazo/"),
                ("Redução aprovada para 2027 (Mix Vale, 20/12/2026)", "https://www.mixvale.com.br/2026/12/20/fgts-reduz-juros-do-minha-casa-minha-vida-e-sobe-teto-de-imovel")),
     "sistemas": "SAC ou Price", "cota": "80", "prazo_max": 420, "confirmado": True,
     "renda_min": "9600.01", "renda_max": "13000", "imovel_max": "600000",
     "opera": "Exige renda familiar bruta de R$ 9.600,01 a R$ 13.000, imóvel de até R$ 600 mil, entrada mínima de 20% e "
              "não ter outro imóvel residencial. Prazo de até 35 anos. Há relatos de cota efetiva menor, de 60% a 70%, conforme a análise de crédito.",
     "fontes_opera": (("Regras da Classe Média (Hub Invest Imóveis)", "https://blog.hubinvestimoveis.com.br/minha-casa-minha-vida-classe-media-a-faixa-ate-13-mil/"),
                      ("Caixa: sistemas SAC e Price", "https://www.caixa.gov.br/voce/habitacao/perguntas-frequentes-novos-financiamentos"))},
    {"nome": "Caixa · SBPE", "indexador": "TR", "taxa": "10.99", "tipo": "efetiva",
     "referencia": "Caixa Notícias de 28/10/2026, conferida em 03/12/2026",
     "observacao": "Taxa EFETIVA a partir de 10,99% a.a. + TR. Com salário na Caixa, débito automático e outro produto, "
                   "o radar MySide de dez/2026 registra a partir de 10,26%.",
     "fontes": (("Tabela com fonte Caixa Notícias (N8, 03/12/2026)", "https://n8incorporadora.com/blog/financiamento-imobiliario-2027"),
                ("Radar MySide, atualizado em 18/12/2026", "https://myside.com.br/guia-imoveis/taxa-juros-financiamento-imobiliario")),
     "sistemas": "SAC ou Price", "cota": "80", "prazo_max": 420, "confirmado": True,
     "opera": "A Caixa oferece SAC e Tabela Price. No SBPE financia até 80% do imóvel no SAC e até 70% na Price, em até 35 anos, "
              "com a TR corrigindo o saldo devedor. Parcela limitada a 30% da renda bruta familiar.",
     "fontes_opera": (("Caixa: perguntas frequentes (SAC, Price, prazo)", "https://www.caixa.gov.br/voce/habitacao/perguntas-frequentes-novos-financiamentos"),
                      ("Cota de 80% no SAC e 70% na Price (Agência Brasil, dez/2025)", "https://www.opovo.com.br/noticias/economia/2025/12/09/amp/caixa-libera-contratacao-de-mais-de-um-financiamento-imobiliario.html"))},
    {"nome": "Banco do Brasil", "indexador": "TR", "taxa": "11.60", "tipo": "efetiva",
     "referencia": "Radar MySide 12/2026 e Larya 22/12/2026",
     "observacao": "A partir de 11,60% a.a. + TR. O radar MySide não diz se a taxa é nominal ou efetiva; o ranking "
                   "da Larya a classifica como efetiva, e assim ela foi tratada.",
     "fontes": (("Radar MySide, atualizado em 18/12/2026", "https://myside.com.br/guia-imoveis/taxa-juros-financiamento-imobiliario"),
                ("Larya, taxas por banco", "https://larya.com.br/melhor-taxa")),
     "sistemas": "SAC (Price em algumas linhas)", "cota": "80", "prazo_max": 420, "confirmado": False,
     "opera": "Prazo de até 420 meses e cota de até 80% no SBPE, segundo guias de mercado; a linha em IPCA do banco usa SAC. "
              "Não achei página do BB que confirme sistema e cota da linha em TR: confira na simulação do banco.",
     "fontes_opera": (("Condições do BB (SP Imóvel, 2026)", "https://www.spimovel.com.br/blog/financiamento-imobiliario-taxas-de-juros-do-banco-do-brasil/3214/"),)},
    {"nome": "BRB", "indexador": "TR", "taxa": "11.36", "tipo": "efetiva",
     "referencia": "Larya, consulta de 22/12/2026",
     "observacao": "Taxa de referência de 11,36% a.a. + TR, classificada como efetiva no ranking da Larya. Banco do Distrito "
                   "Federal que, segundo a Larya, atende o restante do país por correspondentes bancários.",
     "fontes": (("Larya, taxas por banco", "https://larya.com.br/melhor-taxa"),),
     "sistemas": "SAC (Price não confirmada)", "cota": "80", "prazo_max": 420, "confirmado": False,
     "opera": "A Larya simula o BRB em SAC, com prazo de 360 ou 420 meses, e cita cota de até 90% em casos específicos. "
              "Usei 80% por prudência. Sem confirmação em página do banco.",
     "fontes_opera": (("Como funciona o financiamento do BRB (Larya)", "https://larya.com.br/blog/omo-funciona-financiamento-imobiliario-brb/"),)},
    {"nome": "Santander", "indexador": "TR", "taxa": "12.49", "tipo": "efetiva",
     "referencia": "Vigente desde 30/10/2026; radar MySide 12/2026",
     "observacao": "Taxa mínima elevada de 11,69% para 12,49% a.a. + TR em 30/10/2026. As notícias não informam "
                   "se é nominal ou efetiva; tratada como efetiva, como no ranking da Larya.",
     "fontes": (("Santander eleva juros para 12,49% (Paraíba Business)", "https://paraibabusiness.com.br/santander-eleva-juros-do-credito-imobiliario-para-1249-ao-ano/"),
                ("Radar MySide, atualizado em 18/12/2026", "https://myside.com.br/guia-imoveis/taxa-juros-financiamento-imobiliario")),
     "sistemas": "SAC", "cota": "90", "prazo_max": 420, "confirmado": True,
     "opera": "O site do Santander anuncia até 90% do imóvel residencial em até 35 anos, com TR; os comparativos listam SAC "
              "como o sistema do banco. A cota final depende da análise individual.",
     "fontes_opera": (("Santander: crédito imobiliário", "https://www.santander.com.br/banco/credito-financiamento-imobiliario"),)},
    {"nome": "Itaú", "indexador": "TR", "taxa": "12.95", "tipo": "efetiva",
     "referencia": "Vigente desde 29/10/2026",
     "observacao": "Taxa mínima de 12,95% a.a. + TR para quem não é do segmento Private; os 12,89% que aparecem em "
                   "rankings ficaram restritos ao Private. Tipo não informado nas notícias; tratada como efetiva.",
     "fontes": (("Itaú eleva taxa mínima para 12,95% (SBT News, 29/10/2026)", "https://sbtnews.sbt.com.br/noticia/economia/bancos-aumentam-taxa-para-financiamento-da-casa-propria"),
                ("12,89% restrito ao Private (SCC10)", "https://scc10.com.br/economia/itau-tambem-juros-do-financiamento-da-casa-propria/")),
     "sistemas": "SAC", "cota": "90", "prazo_max": 420, "confirmado": True,
     "opera": "O Itaú pede entrada a partir de 10% (cota de até 90%) e dá até 35 anos para pagar. Os guias descrevem o SAC como "
              "sistema do banco; um deles cita também Price.",
     "fontes_opera": (("Itaú: como financiar um imóvel", "https://blog.itau.com.br/artigos/saiba-como-financiar-um-imovel"),
                      ("Condições do Itaú (SP Imóvel, 2026)", "https://www.spimovel.com.br/blog/financiamento-imobiliario-taxas-de-juros-do-itau/3192/"))},
    {"nome": "Bradesco", "indexador": "TR", "taxa": "15.00", "tipo": "efetiva",
     "referencia": "Tabela vigente desde 26/10/2026; radar MySide 12/2026",
     "observacao": "Linha principal a partir de TR + 15,00% a.a. (Private: 13,60%), conforme comunicado do banco aos "
                   "parceiros. Tipo não informado; tratada como efetiva. A média contratada no Bradesco em nov/2026, "
                   "segundo o Banco Central, foi bem menor (11,80% nas taxas reguladas), então vale negociar.",
     "fontes": (("Bradesco sobe juros (ImobiBrasil, comunicado de 26/10/2026)", "https://www.imobibrasil.com.br/blog/bradesco-sobe-juros-do-financiamento-imobiliario/"),
                ("Radar MySide, atualizado em 18/12/2026", "https://myside.com.br/guia-imoveis/taxa-juros-financiamento-imobiliario")),
     "sistemas": "SAC ou Price", "cota": "80", "prazo_max": 360, "confirmado": True,
     "opera": "A cartilha do Bradesco prevê SAC e Tabela Price. Financia até 80% do valor de avaliação. As fontes divergem "
              "sobre o prazo máximo (360 ou 420 meses); usei 360.",
     "fontes_opera": (("Cartilha de crédito imobiliário do Bradesco", "https://banco.bradesco/assets/exclusive/pdf/emprestimos-e-financiamentos/cartilha-credito-imobiliario.pdf"),
                      ("Cota e renda no Bradesco (Larya)", "https://larya.com.br/blog/como-funciona-o-financiamento-imobiliario-do-bradesco-2026/"))},
    {"nome": "Inter", "indexador": "IPCA", "taxa": "10.02", "tipo": "nominal",
     "referencia": "Cotação de referência; piso da ajuda do Inter em 22/12/2026",
     "observacao": "Taxa NOMINAL de 10,02% a.a. + IPCA da cotação de referência, equivalente a 10,49% a.a. efetiva. É o mesmo "
                   "piso que a ajuda do Inter exibia em 22/12/2026 (IPCA + 10,49% a.a.); outra página do banco ainda anunciava 9,99%. "
                   "O Banco Central registra contratos do Inter em TR com média de 9,45% a.a. em nov/2026: vale pedir a cotação em TR.",
     "fontes": (("Ajuda do Inter: residencial a partir de 10,49% a.a. + IPCA", "https://ajuda.inter.co/imobiliario/quais-as-taxas-do-credito-imobiliario-inter"),
                ("Taxas médias por instituição, BCB nov/2026 (Conexão Imóveis)", "https://conexaoimoveis.com.br/tabelas/taxa-financiamento-por-banco")),
     "sistemas": "SAC", "cota": "75", "prazo_max": 420, "confirmado": True,
     "opera": "O Inter informa que amortiza pelo SAC, financia até 75% do imóvel e dá até 35 anos. O saldo é corrigido todo mês "
              "pelo IPCA (há também linha em TR).",
     "fontes_opera": (("Inter: SAC é a forma de amortização", "https://blog.inter.co/sac-sacre-ou-tabela-price-qual-escolher-no-financiamento"),
                      ("Inter: até 35 anos para 75% do imóvel", "https://blog.inter.co/financiamento-imobiliario-inter"))},
    {"nome": "Poupex (média BCB)", "indexador": "TR", "taxa": "9.76", "tipo": "efetiva", "ativo": False,
     "referencia": "Média contratada em nov/2026 (Banco Central); não é oferta",
     "observacao": "Média de 0,78% a.m. (9,76% a.a. efetiva) dos contratos com taxa regulada + TR. Inclui linhas de militares e "
                   "o Pró-Cotista do FGTS, a que você pode não ter acesso, e oscila muito: 10,61% em set, 8,48% em out e 9,76% em nov/2026. "
                   "No Sicoob, a média equivalente ficou mais de 3 pontos abaixo da simulação real: peça a simulação antes de contar com esta taxa.",
     "fontes": (("Taxas médias por instituição, BCB nov/2026 (Conexão Imóveis)", "https://conexaoimoveis.com.br/tabelas/taxa-financiamento-por-banco"),
                ("Poupex mantém taxas após reajustes dos bancos (nov/2026)", "https://www.poupex.com.br/noticia/tem-coisa-que-nao-pode-sair-dos-seus-planos/")),
     "sistemas": "Não confirmado (simulado em SAC)", "cota": "80", "prazo_max": 420, "confirmado": False,
     "opera": "A Poupex atende civis, tem convênios com órgãos públicos e deixa escolher o indexador (TR, IPCA, poupança ou prefixado). "
              "Material antigo cita até 90% do imóvel; não confirmei sistema, cota e prazo atuais para o público civil.",
     "fontes_opera": (("Poupex: indexadores do crédito imobiliário", "https://www.poupex.com.br/noticia/credito-imobiliario-da-fhe-poupex-oferece-as-melhores-condicoes-2/"),)},
    {"nome": "Sicoob · IPCA", "indexador": "IPCA", "taxa": "9.25", "tipo": "nominal",
     "referencia": "Simulador do Sicoob em 22/12/2026 (R$ 350 mil, 100 meses, SAC)",
     "observacao": "Linha SFH: taxa NOMINAL de 9,25% a.a. (9,65% efetiva) + IPCA, com CET de 10,41% a.a. na simulação. "
                   "Cooperativa: é preciso associar-se. O seguro é o da própria simulação: MIP de R$ 51,80 e DFI de R$ 27,68 "
                   "(com a outra seguradora oferecida, R$ 58,91 e R$ 27,72).",
     "fontes": (("Simulador de crédito imobiliário do Sicoob", "https://www.sicoob.com.br/web/creditoimobiliario/simulador"),),
     "sistemas": "SAC ou Price", "cota": "80", "prazo_max": 420, "confirmado": True,
     "seguro": {"mip": "51.80", "dfi": "27.68", "financiado": "350000"},
     "opera": "O Sicoob financia até 80% do valor de avaliação em até 420 meses (uma página do sistema cita até 90%). "
              "No Pró-Cotista a cota é de 90% no SAC e 80% na Price, o que mostra que opera os dois sistemas. O simulador separa "
              "a linha SFH com IPCA, de juro menor, da linha SFI com TR.",
     "fontes_opera": (("Sicoob: crédito imobiliário", "https://www.sicoob.com.br/creditoimobiliario"),
                      ("Sicoob: percentual de financiamento", "https://www.sicoob.com.br/web/creditoimobiliario/conheca/-/most_viewed_assets/4HmTTYc2QXA0/content/h%C3%A1-distin%C3%A7%C3%A3o-de-percentual-de-financiamento-para-im%C3%B3veis-novos-e-usados-"))},
    {"nome": "Sicoob · TR", "indexador": "TR", "taxa": "12.61", "tipo": "nominal",
     "referencia": "Simulador do Sicoob em 22/12/2026 (R$ 350 mil, 100 meses, SAC)",
     "observacao": "Linha SFI: taxa NOMINAL de 12,61% a.a. (13,36% efetiva) + TR, com CET de 14,15% a.a. na simulação. A média que o "
                   "Banco Central registrava para o Sicoob em nov/2026 (10,09% nas taxas reguladas; 11,39% nas de mercado) ficou bem abaixo "
                   "disso: médias contratadas não substituem a simulação. Seguro da própria simulação: MIP de R$ 51,80 e DFI de R$ 27,68.",
     "fontes": (("Simulador de crédito imobiliário do Sicoob", "https://www.sicoob.com.br/web/creditoimobiliario/simulador"),
                ("Taxas médias por instituição, BCB nov/2026 (Conexão Imóveis)", "https://conexaoimoveis.com.br/tabelas/taxa-financiamento-por-banco")),
     "sistemas": "SAC ou Price", "cota": "80", "prazo_max": 420, "confirmado": True,
     "seguro": {"mip": "51.80", "dfi": "27.68", "financiado": "350000"},
     "opera": "Mesma cooperativa e mesmas regras da linha em IPCA; muda o enquadramento (SFI) e o indexador (TR).",
     "fontes_opera": (("Sicoob: crédito imobiliário", "https://www.sicoob.com.br/creditoimobiliario"),)},
    # As duas linhas "média BCB" NÃO são taxas anunciadas: são médias dos contratos fechados em nov/2026.
    # No Sicoob, a média (10,09%) ficou bem abaixo da simulação real em TR (13,36%). Vêm desmarcadas.
    {"nome": "Sicredi (média BCB)", "indexador": "TR", "taxa": "10.54", "tipo": "efetiva", "ativo": False,
     "referencia": "Média contratada em nov/2026 (Banco Central); não é oferta",
     "observacao": "Média de 0,84% a.m. (10,54% a.a. efetiva) dos contratos com taxa regulada + TR. Cooperativa: é preciso "
                   "associar-se, e a taxa muda conforme a cooperativa e o perfil. No Sicoob, a média equivalente ficou mais de 3 pontos "
                   "abaixo da simulação real: peça a simulação antes de contar com esta taxa.",
     "fontes": (("Taxas médias por instituição, BCB nov/2026 (Conexão Imóveis)", "https://conexaoimoveis.com.br/tabelas/taxa-financiamento-por-banco"),),
     "sistemas": "SAC", "cota": "90", "prazo_max": 420, "confirmado": True,
     "opera": "O Sicredi anuncia até 90% do bem, prestações decrescentes pelo sistema de amortização constante e prazo de até 35 anos.",
     "fontes_opera": (("Sicredi: crédito imobiliário", "https://www.sicredi.com.br/site/credito/para-voce/credito-imobiliario/"),)},
)
# Regras gerais do financiamento habitacional usadas nas verificações.
REGRAS_GERAIS = (
    "Todos os bancos em que encontrei a informação operam o SAC (para a Poupex não confirmei); Caixa, Bradesco e Sicoob "
    "também oferecem a Tabela Price. A norma do Conselho "
    "Monetário (Resolução 4.676/2018) limita o crédito a 80% da avaliação do imóvel, ou 90% quando o sistema é SAC, e é dela "
    "a tarifa mensal de administração de R$ 25,00. Os bancos limitam a parcela a 30% da renda bruta familiar e exigem que "
    "idade + prazo não passe de 80 anos e 6 meses. Os seguros MIP (morte e invalidez, cresce com a idade) e DFI (danos ao "
    "imóvel) são obrigatórios e mudam de banco para banco."
)
FONTES_REGRAS = (
    ("Resolução CMN 4.676/2018 (Banco Central)", "https://normativos.bcb.gov.br/Lists/Normativos/Attachments/50628/Res_4676_v12_L.pdf"),
    ("Tarifa de administração de R$ 25,00 e limite de idade (CCCPM/Marinha)", "https://www.marinha.mil.br/cccpm/node/730"),
    ("Inter: limite de 30% da renda (Lei 8.692/1993)", "https://blog.inter.co/duvidas-comuns-sobre-financiamento-imobiliario"),
    ("Seguro MIP cresce com a idade (B3 Bora Investir)", "https://borainvestir.b3.com.br/objetivos-financeiros/organizar-as-contas/ha-uma-regra-de-ouro-para-baratear-o-financiamento-imobiliario-saiba-qual/"),
)
# Pesquisados e deixados de fora em 22/12/2026: Nubank e Mercado Pago não ofereciam financiamento para
# compra de imóvel; o C6 Bank só tinha crédito com garantia de imóvel (para quem já é dono) e consórcio.
BANCOS_SEM_LINHA = ("Nubank e Mercado Pago não ofereciam financiamento para compra de imóvel em 22/12/2026; "
                    "o C6 Bank só tinha crédito com garantia de imóvel e consórcio. Por isso não aparecem na tabela.")
# Paleta categórica (ordem fixa por instituição) nos passos claro e escuro.
CORES_SERIES = {"light": ["#257de0", "#f47230", "#00b894", "#f2a600", "#ee7fac", "#008a17", "#6a4ce2", "#ec4647"],
                "dark": ["#338ced", "#e76624", "#00a888", "#d28e05", "#e24d8b", "#0aac23", "#9887ef", "#eb6263"]}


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


# ÍNDICES INCORPORADOS, INDEXADORES E CONVERSÃO DE TAXAS
INDEXADORES = ("TR", "IPCA", "Sem correção")
SISTEMAS = ("SAC", "Price")
LIMITE_IDADE_MESES = 80 * 12 + 6        # idade + prazo ao fim do contrato
COMPROMETIMENTO_RENDA = Decimal("0.30")  # parcela sobre a renda bruta familiar
FONTE_EMBUTIDA = "Histórico BCB incorporado + projeções"


@lru_cache(maxsize=1)
def _historico_embutido() -> dict[str, dict[str, Decimal]]:
    resultado: dict[str, dict[str, Decimal]] = {}
    ano0, mes0 = HISTORICO_BCB_INICIO
    for nome, texto in HISTORICO_BCB_TEXTO.items():
        for i, valor in enumerate(texto.split()):
            ano, indice = divmod(ano0 * 12 + mes0 - 1 + i, 12)
            resultado.setdefault(f"{ano}-{indice + 1:02d}", {})[nome] = decimal(valor) / 100
    return resultado


def historico_embutido() -> dict[str, dict[str, Decimal]]:
    """INCC, IPCA e TR publicados até a data de consulta, sem acesso à internet."""
    return {chave: dict(valores) for chave, valores in _historico_embutido().items()}


def mesclar_historicos(base: Mapping, novo: Mapping) -> dict[str, dict[str, Decimal]]:
    """O histórico novo prevalece mês a mês e índice a índice; nada vira zero."""
    resultado = {chave: dict(valores) for chave, valores in base.items()}
    for chave, valores in novo.items():
        resultado.setdefault(chave, {}).update(valores)
    return resultado


def medias_da_janela(rotulo: str) -> dict[str, Decimal] | None:
    """Médias em % ao mês da janela escolhida; None para valores personalizados."""
    janela = JANELAS_MEDIAS.get(rotulo)
    if janela is None:
        return None
    origem = MEDIAS_V51 if janela == "v51" else MEDIAS_BCB[janela]
    return {nome: Decimal(valor) for nome, valor in origem.items()}


def janela_das_medias(incc_pct, ipca_pct, tr_pct) -> str:
    """Reconhece qual janela corresponde aos percentuais mensais informados."""
    try:
        atual = {"INCC": decimal(incc_pct), "IPCA": decimal(ipca_pct), "TR": decimal(tr_pct)}
    except ValueError:
        return "Personalizado"
    for rotulo in JANELAS_MEDIAS:
        medias = medias_da_janela(rotulo)
        if medias and all(abs(medias[k] - atual[k]) < Decimal("0.00005") for k in medias):
            return rotulo
    return "Personalizado"


def pct_br(valor, casas: int = 2) -> str:
    return f"{decimal(valor):.{casas}f}%".replace(".", ",")


def nominal_de_efetiva(efetiva_pct) -> Decimal:
    """Taxa nominal anual (12 × taxa mensal) equivalente a uma efetiva anual.

    O SAC cobra juros mensais: mensal = (1 + efetiva) ** (1/12) − 1.
    Ex.: 10,99% a.a. efetiva → 0,8727% a.m. → 10,4724% a.a. nominal.
    """
    base = 1 + decimal(efetiva_pct) / 100
    if base <= 0:
        raise ValueError("Taxa efetiva inválida.")
    mensal = base ** (Decimal(1) / Decimal(12)) - 1
    return (mensal * 1200).quantize(Decimal("0.0001"), rounding=ROUND_HALF_UP)


def efetiva_de_nominal(nominal_pct) -> Decimal:
    mensal = decimal(nominal_pct) / 1200
    return (((1 + mensal) ** 12 - 1) * 100).quantize(Decimal("0.0001"), rounding=ROUND_HALF_UP)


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
class Banco:
    """Condições de qualquer banco: taxa nominal, indexador, sistema de amortização,
    cota máxima, tarifa, despesas e modelo de seguro. `Inter` é um apelido antigo."""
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
    instituicao: str = "Inter"
    indexador: str = "IPCA"  # TR, IPCA ou Sem correção
    sistema: str = "SAC"     # SAC ou Price
    cota_pct: Decimal = ZERO  # crédito máximo em % da avaliação; zero = sem limite
    mip_taxa_mensal: Decimal = ZERO  # seguro por banco: MIP como fração do saldo ao mês

    @property
    def fase(self) -> str:
        return f"{self.instituicao} / {self.sistema}"

    @property
    def taxa_mensal(self) -> Decimal:
        return self.nominal_anual_pct / Decimal("1200")

    @property
    def efetiva_anual_pct(self) -> Decimal:
        return ((1 + self.taxa_mensal) ** 12 - 1) * 100

    def validar(self):
        if self.indexador not in INDEXADORES:
            raise ValueError("Indexador do banco desconhecido: use TR, IPCA ou Sem correção.")
        if self.sistema not in SISTEMAS:
            raise ValueError("Sistema de amortização desconhecido: use SAC ou Price.")
        if not ZERO <= decimal(self.cota_pct) <= 100:
            raise ValueError("A cota de financiamento deve estar entre 0% e 100%.")
        if not str(self.instituicao).strip() or "/" in str(self.instituicao):
            raise ValueError("Informe o nome da instituição, sem barras.")
        if type(self.apos_parcela) is not int or self.apos_parcela < 0:
            raise ValueError("Informe uma quantidade inteira de parcelas antes da transferência.")
        if type(self.prazo_meses) is not int or not 1 <= self.prazo_meses <= 420:
            raise ValueError("O prazo escolhido no banco deve ser de 1 a 420 meses.")
        if type(self.financiar_chaves) is not bool:
            raise ValueError("A opção de financiar as chaves deve ser verdadeira ou falsa.")
        if not ZERO <= decimal(self.nominal_anual_pct) <= 100:
            raise ValueError("Taxa nominal anual do banco inválida.")
        for nome in ("despesas_financiadas", "tarifa_mensal", "dfi_estimado", "seguro_fixo", "entrada_compra"):
            valor = decimal(getattr(self, nome))
            if valor < 0 or dinheiro(valor) != valor:
                raise ValueError(f"{nome}: use um valor não negativo com até dois decimais.")
        if self.seguro_modo not in ("perfil_pdf", "fixo", "estimado", "por_banco"):
            raise ValueError("Modelo de seguro desconhecido.")
        if not ZERO <= decimal(self.mip_taxa_mensal) <= Decimal("0.01"):
            raise ValueError("O MIP mensal deve ficar entre 0% e 1% do saldo.")
        if self.seguro_modo == "perfil_pdf" and self.dfi_estimado > Decimal("71.17"):
            raise ValueError("A parte fixa estimada não pode superar o menor seguro do PDF (R$ 71,17).")


Inter = Banco  # nome usado até a versão 6.0


@dataclass
class Indices:
    incc_mensal: Decimal = Decimal("0.005446")
    ipca_mensal: Decimal = Decimal("0.004669")
    defasagem: int = 2
    historico: dict[str, dict[str, Decimal]] = field(default_factory=dict)
    piso_zero: bool = False
    defasagem_incc: int | None = None
    defasagem_banco: int | None = None
    tr_mensal: Decimal = Decimal("0.001306")  # média geométrica de 36 meses (ver MEDIAS_BCB)
    defasagem_tr: int = 1  # a TR do mês anterior corrige o saldo no vencimento

    def validar(self):
        if type(self.defasagem_tr) is not int or not 0 <= self.defasagem_tr <= 12:
            raise ValueError("A defasagem da TR deve estar entre zero e 12 meses.")
        for valor in (self.defasagem_incc,self.defasagem_banco):
            if valor is not None and (type(valor) is not int or not 0 <= valor <= 12):
                raise ValueError("As defasagens específicas devem estar entre zero e 12 meses.")
        if type(self.piso_zero) is not bool:
            raise ValueError("O piso zero deve ser verdadeiro ou falso.")
        if type(self.defasagem) is not int or not 0 <= self.defasagem <= 12:
            raise ValueError("A defasagem deve estar entre zero e 12 meses.")
        for valor in [self.incc_mensal, self.ipca_mensal, self.tr_mensal]:
            if not Decimal("-1") < decimal(valor) <= Decimal("1"):
                raise ValueError("Os índices mensais devem ser maiores que -100% e até 100%.")
        for chave, valores in self.historico.items():
            _parse_mes(chave)
            for indice, valor in valores.items():
                if indice not in ("INCC", "IPCA", "TR") or not Decimal("-1") < decimal(valor) <= 1:
                    raise ValueError("Índice histórico inválido.")

    def obter(self, data: date, nome: str, banco: bool = False) -> tuple[Decimal, str, str]:
        if nome == "Sem correção":
            return ZERO, "Não aplicada", ""
        if nome not in ("INCC", "IPCA", "TR"):
            raise ValueError(f"Índice desconhecido: {nome}.")
        atraso=(self.defasagem_tr if nome=="TR" else self.defasagem_banco if banco
                else self.defasagem_incc if nome=="INCC" else self.defasagem)
        referencia = somar_meses(data, -(self.defasagem if atraso is None else atraso)).strftime("%Y-%m")
        registro = self.historico.get(referencia, {})
        if nome in registro:
            taxa, origem = registro[nome], "Histórico informado"
        else:
            # Mês sem índice publicado: usa a média projetada, nunca zero.
            taxa = {"INCC": self.incc_mensal, "IPCA": self.ipca_mensal, "TR": self.tr_mensal}[nome]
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


def eh_banco(linha: Linha) -> bool:
    """Prestação bancária de qualquer instituição (fase 'Nome / SAC' ou 'Nome / Price')."""
    return linha.fase.endswith((" / SAC", " / Price"))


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
    complemento_a_vista: Decimal = ZERO  # parte do saldo que a cota do banco não cobre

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
    # Projeções: médias geométricas de 36 meses do BCB. Passado: histórico incorporado.
    medias = medias_da_janela(JANELA_PADRAO)
    return Indices(incc_mensal=medias["INCC"] / 100, ipca_mensal=medias["IPCA"] / 100, tr_mensal=medias["TR"] / 100,
                   defasagem=1,defasagem_incc=1,defasagem_banco=2,historico=historico_embutido())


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


def seguro_inter(config: Banco, numero: int, saldo_corrigido: Decimal) -> Decimal:
    """Seguro mensal do banco (MIP + DFI). Vale para qualquer instituição: é o modelo
    de 'Meu contrato', não uma apólice específica de cada banco."""
    if config.seguro_modo == "fixo":
        return dinheiro(config.seguro_fixo)
    if config.seguro_modo == "por_banco":
        # Seguro tirado da simulação do próprio banco: DFI fixo + MIP proporcional ao saldo.
        return dinheiro(config.dfi_estimado + saldo_corrigido * config.mip_taxa_mensal)
    if config.seguro_modo == "estimado":
        # Referência informada: seguro inicial 147,85 = DFI presumido 69,14 + MIP 78,71.
        # MIP aproximado acompanha o saldo. O DFI já é escalado pelo valor do imóvel.
        # Não reproduz faixa etária, reenquadramentos nem uma apólice individual.
        mip = saldo_corrigido * (Decimal("78.71") / Decimal("350000"))
        return dinheiro(config.dfi_estimado + mip)
    tabela = ler_referencia()
    posicao = min(numero, len(tabela)) - 1
    ref = tabela[posicao]
    saldo_ref = Decimal("350000") * (Decimal(240 - posicao) / 240)
    # DFI é uma hipótese ajustável. A parcela variável é inferida do PDF,
    # inclusive seus degraus ao longo do tempo, e aplicada ao novo saldo.
    taxa_mip_inferida = max(ZERO, ref["seguros"] - config.dfi_estimado) / saldo_ref
    return dinheiro(config.dfi_estimado + saldo_corrigido * taxa_mip_inferida)


def _bases_price(principal_base: Decimal, prazo: int, taxa: Decimal) -> list[Decimal]:
    """Amortizações de uma Tabela Price sem correção; a última fecha o principal."""
    if taxa == 0:
        return dividir_centavos(principal_base, prazo)
    saldo, bases = principal_base, []
    prestacao = saldo * taxa / (1 - (1 + taxa) ** (-prazo))
    for i in range(prazo):
        amortizacao = saldo if i == prazo - 1 else min(saldo, dinheiro(prestacao - saldo * taxa))
        bases.append(amortizacao)
        saldo -= amortizacao
    return bases


def simular_financiamento(principal: Decimal, primeira: date, prazo: int,
                          config: Banco, indices: Indices,
                          principal_base: Decimal | None = None,
                          deslocamento_seguro: int = 0) -> tuple[Linha, ...]:
    """Financiamento de qualquer banco, mês a mês.

    `config.indexador` corrige o saldo (TR, IPCA ou Sem correção). `config.sistema` define a
    amortização: no SAC, saldo corrigido ÷ meses restantes; na Price, a prestação é recalculada
    todo mês sobre o saldo corrigido e o prazo restante (parcelas iguais quando não há correção).
    Os juros incidem sobre o saldo corrigido nos dois sistemas.
    """
    config.validar()
    indices.validar()
    if type(deslocamento_seguro) is not int or deslocamento_seguro < 0:
        raise ValueError("O deslocamento do perfil de seguro deve ser inteiro e não negativo.")
    principal = dinheiro(principal)
    if principal <= 0 or not 1 <= prazo <= 1000:
        raise ValueError("Principal ou prazo bancário inválido.")
    saldo = principal
    linhas = []
    taxa_juros = config.taxa_mensal
    base_total = principal if principal_base is None else dinheiro(principal_base)
    bases = (_bases_price(base_total, prazo, taxa_juros) if config.sistema == "Price"
             else dividir_centavos(base_total, prazo))
    for i in range(prazo):
        data = vencimento(primeira, i)
        inicial = saldo
        taxa, origem, referencia = indices.obter(data, config.indexador, banco=True)
        correcao = dinheiro(saldo * taxa)
        corrigido = saldo + correcao
        juros = dinheiro(corrigido * taxa_juros)
        # O indexador (TR ou IPCA) integra a dívida; não é cobrado como taxa extra.
        if i == prazo - 1:
            amortizacao = corrigido
        elif config.sistema == "Price" and taxa_juros > 0:
            prestacao = corrigido * taxa_juros / (1 - (1 + taxa_juros) ** (-(prazo - i)))
            amortizacao = dinheiro(prestacao) - juros
        else:
            amortizacao = dinheiro(corrigido / (prazo - i))
        saldo = corrigido - amortizacao
        linhas.append(Linha(
            data, config.fase, inicial, bases[i], amortizacao - bases[i], correcao,
            juros, seguro_inter(config, i + 1 + deslocamento_seguro, corrigido), dinheiro(config.tarifa_mensal),
            saldo, config.indexador, taxa, origem, referencia, i + 1, taxa_juros,
        ))
    if saldo != 0:
        raise ArithmeticError(f"O cronograma de {config.instituicao} não quitou o saldo.")
    return tuple(linhas)


simular_sac = simular_financiamento  # nome usado até a versão 6.0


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
        "banco_compra": desde_compra(banco.prazo_meses, f"Inter desde a compra · {banco.prazo_meses} meses escolhidos"),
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


def limite_de_credito(banco: Banco, avaliacao) -> Decimal | None:
    """Crédito máximo = cota do banco × valor de avaliação. None: sem limite aplicado."""
    if avaliacao is None or not banco.cota_pct:
        return None
    return dinheiro(decimal(avaliacao) * banco.cota_pct / 100)


def _transferir_estado(c: Contrato, banco: Banco, indices: Indices,
                       estado: EstadoDivida, prazo: int, nome: str, avaliacao=None) -> Cenario:
    """O banco quita a construtora no corte. Se a cota não cobrir saldo + despesas
    financiadas, a diferença é paga à vista na data do repasse (complemento)."""
    if estado.saldo <= 0:
        raise ValueError("Não há saldo positivo a transferir nesta data.")
    necessario = dinheiro(estado.saldo + banco.despesas_financiadas)
    limite = limite_de_credito(banco, avaliacao)
    complemento = max(ZERO, necessario - limite) if limite is not None else ZERO
    if complemento >= estado.saldo:
        raise ValueError(f"{banco.instituicao}: a cota de financiamento não cobre o saldo a quitar.")
    principal = necessario - complemento
    fracao = complemento / estado.saldo
    base_c = dinheiro(estado.base * fracao)
    juros_c = dinheiro(estado.juros_decorridos * fracao)
    correcao_c = complemento - base_c - juros_c
    anteriores = estado.linhas
    if complemento:
        anteriores += (Linha(estado.data, "Complemento à vista no repasse", saldo_inicial=estado.saldo, base=base_c,
                             correcao_paga=correcao_c, juros=juros_c, saldo_final=estado.saldo - complemento),)
    primeira = vencimento(c.primeira_pos, estado.parcelas_finais_pagas)
    credito = simular_financiamento(
        principal, primeira, prazo, banco, indices,
        principal_base=(estado.base - base_c) + (estado.juros_decorridos - juros_c) + banco.despesas_financiadas,
        deslocamento_seguro=estado.parcelas_finais_pagas)
    futuras_despesas=tuple(d for d in c.despesas_programadas if d.data>estado.data)
    return Cenario(nome, _incluir_despesas(anteriores + credito,futuras_despesas), principal, prazo,
                    banco.despesas_financiadas, data_transferencia=estado.data,
                    base_transferida=estado.base - base_c, correcao_transferida=estado.correcao - correcao_c,
                    parcelas_finais_pagas=estado.parcelas_finais_pagas,
                    juros_quitacao_financiados=estado.juros_decorridos - juros_c,
                    complemento_a_vista=complemento)


def simular_transferencia(c: Contrato, banco: Inter, indices: Indices,
                          apos_parcela: int, prazo: int | None = None) -> Cenario:
    c.validar(); banco.validar(); indices.validar()
    estado = estado_da_divida(c, indices, apos_parcela)
    prazo = banco.prazo_meses if prazo is None else prazo
    return _transferir_estado(c, banco, indices, estado, prazo,
                              f"{banco.instituicao} após {apos_parcela} mensais · {prazo} meses")


def comparar(c: Contrato, banco: Banco, indices: Indices, avaliacao=None) -> dict[str, Cenario]:
    """Construtora × o banco informado, no momento de repasse escolhido.

    `avaliacao` (opcional) ativa a cota do banco: o que exceder cota × avaliação é pago à vista.
    """
    validar_comparador(c); banco.validar(); indices.validar()
    if not 0 <= banco.apos_parcela < c.meses_pos:
        raise ValueError("Escolha uma transferência anterior à quitação do contrato.")
    if banco.entrada_compra >= c.valor_imovel:
        raise ValueError("A entrada do exercício desde a compra deve ser menor que o imóvel.")
    nome = banco.instituicao
    estado = estado_da_divida(c, indices, banco.apos_parcela)
    referencia = c.meses_pos - banco.apos_parcela
    construtora = simular_construtora(c, indices)
    principal_compra = dinheiro(c.valor_imovel - banco.entrada_compra + banco.despesas_financiadas)
    primeira_compra = vencimento(c.primeira_parcela,
        -distancia_meses(somar_meses(c.assinatura, 1), c.primeira_parcela))
    entrada = Linha(mes(c.assinatura), f"Entrada à vista / {nome}", c.valor_imovel,
                    base=banco.entrada_compra, saldo_final=principal_compra)
    def compra(prazo):
        return Cenario(f"{nome} desde a compra · {prazo} meses",
            _incluir_despesas((entrada,) + simular_financiamento(principal_compra, primeira_compra, prazo, banco, indices),c.despesas_programadas),
            principal_compra, prazo, banco.despesas_financiadas)
    return {
        "construtora": construtora,
        "banco_referencia": _transferir_estado(c,banco,indices,estado,referencia,
            f"{nome} no mesmo prazo final · {referencia} meses", avaliacao),
        "banco_escolhido": _transferir_estado(c,banco,indices,estado,banco.prazo_meses,
            f"{nome} no prazo escolhido · {banco.prazo_meses} meses", avaliacao),
        "banco_compra_referencia": compra(c.meses_pos),
        "banco_compra": compra(banco.prazo_meses),
    }


def _maior_mes_final(c: Contrato, linhas: tuple[Linha, ...],
                     depois_de: date | None = None) -> Decimal:
    mensal = defaultdict(lambda: ZERO)
    for l in linhas:
        if l.data >= c.primeira_pos and (depois_de is None or l.data > depois_de):
            mensal[mes(l.data)] += l.pagamento
    return max(mensal.values(), default=ZERO)


def estudar_momentos(c: Contrato, banco: Banco, indices: Indices,
                     restricoes: RestricoesEstudo | None = None, avaliacao=None) -> list[dict]:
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
            try:
                cs = _transferir_estado(c,banco,indices,estado,prazo,
                                        f"Transferir após {k} mensais", avaliacao)
            except ValueError:
                continue  # a cota do banco não cobre o saldo neste corte
            banco_linhas = [l for l in cs.linhas if eh_banco(l)]
            motivos = []
            if restricoes.limite_mensal_construtora and maior_pre > restricoes.limite_mensal_construtora:
                motivos.append("Desembolso mensal anterior supera o limite")
            if restricoes.financiamento_minimo and cs.saldo_financiado < restricoes.financiamento_minimo:
                motivos.append("Crédito inferior ao mínimo informado")
            resultados.append({
                "criterio": criterio, "acao": "Transferir", "apos_parcela": k,
                "data_corte": estado.data.isoformat(),
                "primeira_banco": banco_linhas[0].data.isoformat(),
                "prazo_banco": prazo, "base_remanescente": estado.base,
                "correcao_acumulada": estado.correcao, "saldo_quitacao_estimado": estado.saldo,
                "hipotese_quitacao": c.hipotese_quitacao,
                "regime_juros":c.regime_juros,
                "custos_paralelos_futuros":sum((d.valor for d in c.despesas_programadas if d.data>estado.data),ZERO),
                "juros_decorridos_quitacao": estado.juros_decorridos,
                "despesas_financiadas": banco.despesas_financiadas,
                "complemento_a_vista": cs.complemento_a_vista,
                "principal_banco": cs.saldo_financiado, "pago_construtora": estado.pago,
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
            "data_corte":"", "primeira_banco":"", "prazo_banco":0,
            "base_remanescente":ZERO,"correcao_acumulada":ZERO,
            "hipotese_quitacao":c.hipotese_quitacao,"regime_juros":c.regime_juros,
            "custos_paralelos_futuros":ZERO,"juros_decorridos_quitacao":ZERO,
            "saldo_quitacao_estimado":ZERO,"despesas_financiadas":ZERO,"complemento_a_vista":ZERO,
            "principal_banco":ZERO,"pago_construtora":base.total,"total_banco":ZERO,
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
        parcelas_inter = [l for l in cenario.linhas if eh_banco(l)]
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
        raise ValueError("CSV de índices: use as colunas mes;incc_pct;ipca_pct (tr_pct é opcional).")
    resultado = {}
    for numero, linha in enumerate(leitor, 2):
        chave = _parse_mes((linha.get("mes") or "").strip())
        if chave in resultado:
            raise ValueError(f"Mês repetido no CSV: {chave}.")
        resultado[chave] = {}
        for coluna, indice in [("incc_pct", "INCC"), ("ipca_pct", "IPCA"), ("tr_pct", "TR")]:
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
        if versao not in ("1.0", "2.0", "2.1", "3.0", "3.1", "4.0", "5.0", "6.0", "7.0"):
            raise ValueError("Versão do arquivo de parâmetros não suportada.")
        dc = dict(dados["contrato"])
        if versao in ("4.0","5.0","6.0","7.0") and dc.get("regime_juros","simples")!="simples":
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
        db = dict(dados["banco"] if "banco" in dados else dados["inter"])
        for campo in ("cota_pct", "mip_taxa_mensal"):
            if campo in db:
                db[campo] = decimal(db[campo])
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
        if "tr_mensal" in di:  # arquivos anteriores à 6.0 não tinham TR: vale o padrão
            di["tr_mensal"] = decimal(di["tr_mensal"])
        di["historico"] = {chave: {k: decimal(v) for k, v in valores.items()}
                            for chave, valores in di["historico"].items()}
        indices = Indices(**di)
        validar_comparador(c)
        if db["apos_parcela"] >= c.meses_pos:
            raise ValueError("A transferência escolhida deve ser anterior à última mensal final.")
        b.validar()
        indices.validar()
        if b.entrada_compra >= c.valor_imovel:
            raise ValueError("Entrada do exercício desde a compra maior ou igual ao preço do imóvel.")
        return c, b, indices
    except (KeyError, TypeError, AttributeError, json.JSONDecodeError) as exc:
        raise ValueError("Arquivo de parâmetros inválido. Use parametros.json exportado pelo aplicativo.") from exc


def baixar_indices_bcb(inicio: date, fim: date, serie_incc: int = 192,
                       hoje: date | None = None) -> dict[str, dict[str, Decimal]]:
    """Obtém só dados publicados. Não converte ausências em inflação zero.

    INCC e IPCA são mensais. A TR (série 226) é diária: cada registro vale para o período
    iniciado em `data`. Consolida-se um valor por mês, o do período que começa no dia 1º
    (preferindo o que termina no dia 1º do mês seguinte), igual à série mensal 7811.
    Uso opcional, acionado por botão; o aplicativo já traz o histórico incorporado.
    """
    if serie_incc not in (192, 7456):
        raise ValueError("Escolha a série INCC 192 ou 7456.")
    fim = min(mes(fim), mes(hoje or date.today()))
    inicio = mes(inicio)
    resultado: dict[str, dict[str, Decimal]] = {}
    if inicio > fim:
        return resultado
    for serie, nome in ((serie_incc, "INCC"), (433, "IPCA"), (226, "TR")):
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
                dia = datetime.strptime(item["data"], "%d/%m/%Y")
                chave = dia.strftime("%Y-%m")
                if nome == "TR":
                    termino = str(item.get("datafim") or item.get("dataFim") or "")
                    if dia.day != 1 or ("TR" in resultado.get(chave, {}) and not termino.startswith("01/")):
                        continue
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


def parametros_json(c, b, ix, origem, restricoes=None, bancos=None, banco_analise=None, perfil=None, seguros=None):
    validar_comparador(c)
    contrato = asdict(c)
    contrato.pop("regime_juros", None)  # regra única: simples
    banco = asdict(b)
    banco.pop("financiar_chaves", None)
    dados = {
        "versao": "7.0",
        "contrato": contrato,
        "banco": banco,
        "indices": asdict(ix),
        "origem_indices": origem,
        "restricoes_estudo": asdict(restricoes or RestricoesEstudo()),
        "regra_modelo": "Construtora em 100 parcelas pós-chaves, juros simples; bancos em SAC ou Price, com TR, IPCA ou sem correção.",
        "bancos": list(bancos or []),
        "seguros_bancos": list(seguros or []),
        "banco_analise": banco_analise or b.instituicao,
        "perfil": asdict(perfil) if perfil is not None else {},
        "taxas_bancos_pesquisa": TAXAS_BANCOS_PESQUISA,
    }
    return json.dumps(dados, ensure_ascii=False, indent=2, default=serializar).encode("utf-8")


def resumo_resultados(c, b, ix, cenarios):
    corte = estado_da_divida(c, ix, b.apos_parcela).data
    linhas = []
    for chave, cs in cenarios.items():
        banco = [l for l in cs.linhas if eh_banco(l)]
        anterior = sum((l.pagamento for l in cs.linhas if l.data <= corte), ZERO)
        linhas.append({
            "Cenário": cs.nome,
            "Total da compra (R$)": cs.total,
            "Pagamentos até o corte (R$)": anterior,
            "Pagamentos depois do corte (R$)": cs.total - anterior,
            "Acima do preço original (R$)": cs.total - c.valor_imovel,
            "Pagamentos fora do banco (R$)": sum((l.pagamento for l in cs.linhas if not eh_banco(l)), ZERO),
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
        z.writestr("comparacao_financiamento.xlsx", exportar_xlsx(c, b, ix, cenarios, estudo, restricoes, origem))
        for chave, cs in cenarios.items():
            z.writestr(chave + ".csv", csv_brasileiro(linhas_exportaveis(cs)))
        z.writestr("resumo.csv", csv_brasileiro(resumo_resultados(c, b, ix, cenarios)))
        estado = estado_da_divida(c, ix, b.apos_parcela)
        z.writestr("parcelas_atualizadas_no_corte.csv", csv_brasileiro(parcelas_atualizadas_no_corte(c, estado)))
        if estudo is not None:
            z.writestr("estudo_momentos.csv", csv_brasileiro(estudo))
    return destino.getvalue()


# PADRÕES PARA ESTIMATIVA E PLANEJAMENTO
FONTES_INTER = {
    "IPCA e recálculo": "https://inter.co/pra-voce/financiamento-imobiliario/residencial/",
    "SAC e juros sobre o saldo": "https://blog.inter.co/calculadora-de-financiamento-imobiliario/",
    "Seguros MIP e DFI": "https://blog.inter.co/duvidas-comuns-sobre-financiamento-imobiliario/",
}


def banco_estimado(valor_imovel, entrada=ZERO, prazo=240, apos=0):
    """Padrões da cotação de referência, ajustados ao imóvel/saldo de cada usuário."""
    dfi = dinheiro(decimal(valor_imovel) * Decimal("69.14") / Decimal("460000"))
    return Inter(seguro_modo="estimado", dfi_estimado=dfi,
                 entrada_compra=dinheiro(entrada), prazo_meses=prazo, apos_parcela=apos)


def valores_mensais(cenario, depois_de=None):
    """Desembolso total do mês, inclusive reforços e custos separados."""
    grupos = {}
    for l in cenario.linhas:
        if depois_de is not None and l.data <= depois_de:
            continue
        d = mes(l.data)
        r = grupos.setdefault(d, {"Mês": d, "Pagamento": ZERO, "Amortização": ZERO,
            "Correção": ZERO, "Juros": ZERO, "Seguros": ZERO, "Custos": ZERO, "Saldo": ZERO})
        for chave, valor in [("Pagamento", l.pagamento), ("Amortização", l.base),
            ("Correção", l.correcao_paga), ("Juros", l.juros), ("Seguros", l.seguros), ("Custos", l.tarifas)]:
            r[chave] += valor
        r["Saldo"] = l.saldo_final
    return [grupos[d] for d in sorted(grupos)]


def composicao_parcelas(cenario, depois_de=None):
    """Componentes efetivamente pagos, por vencimento, sem somar a correção
    integral do saldo outra vez. A correção paga já integra a amortização.
    """
    return [{
        "Vencimento": l.data,
        "Parcela": f"{l.fase} · {l.numero}" if l.numero else l.fase,
        "Total da parcela (R$)": l.pagamento,
        "Amortização base (R$)": l.base,
        "Correção monetária paga (R$)": l.correcao_paga,
        "Juros (R$)": l.juros,
        "Seguros (R$)": l.seguros,
        "Tarifas e despesas (R$)": l.tarifas,
        "Saldo após pagamento (R$)": l.saldo_final,
    } for l in cenario.linhas if depois_de is None or l.data > depois_de]


def composicao_mensal(cenario, depois_de=None):
    """A mesma composição, reunindo mensal, chaves e despesas no seu mês."""
    return [{
        "Mês": r["Mês"], "Amortização base (R$)": r["Amortização"],
        "Correção monetária paga (R$)": r["Correção"], "Juros (R$)": r["Juros"],
        "Seguros (R$)": r["Seguros"], "Tarifas e despesas (R$)": r["Custos"],
        "Total do mês (R$)": r["Pagamento"], "Saldo ao fim do mês (R$)": r["Saldo"],
    } for r in valores_mensais(cenario, depois_de)]


def plano_mensal(cenarios, depois_de=None):
    chaves = ["construtora", "banco_referencia", "banco_escolhido"]
    mapas = {k: {r["Mês"]: r["Pagamento"] for r in valores_mensais(cenarios[k], depois_de)} for k in chaves}
    meses = sorted(set().union(*(m.keys() for m in mapas.values())))
    hoje = mes(datetime.now(ZoneInfo("America/Sao_Paulo")).date())
    return [{"Mês": d, "Construtora (R$)": mapas["construtora"].get(d, ZERO),
        "Banco mesmo término (R$)": mapas["banco_referencia"].get(d, ZERO),
        "Banco prazo escolhido (R$)": mapas["banco_escolhido"].get(d, ZERO),
        "Período": "Histórico simulado" if d <= hoje else "Projeção"} for d in meses]


# COMPARAÇÃO MULTIBANCOS
@dataclass(frozen=True)
class Perfil:
    """Comprador e imóvel, para as verificações de cota, renda, idade e valor presente.

    Zero significa "não informado": sem avaliação, usa-se o preço de compra; sem renda
    ou idade, a verificação correspondente é pulada.
    """
    avaliacao: Decimal = ZERO
    renda: Decimal = ZERO
    idade: int = 0
    aplicar_cota: bool = True
    desconto_anual_pct: Decimal = ZERO

    def validar(self):
        if decimal(self.avaliacao) < 0 or decimal(self.renda) < 0:
            raise ValueError("Avaliação e renda não podem ser negativas.")
        if type(self.idade) is not int or not 0 <= self.idade <= 100:
            raise ValueError("Informe a idade em anos completos, de 0 a 100 (zero para não verificar).")
        if not ZERO <= decimal(self.desconto_anual_pct) <= 100:
            raise ValueError("A taxa de desconto deve estar entre 0% e 100% ao ano.")

    def avaliacao_usada(self, c: Contrato) -> Decimal | None:
        """Base da cota: avaliação informada ou, sem ela, o preço de compra. None: cota desligada."""
        if not self.aplicar_cota:
            return None
        return dinheiro(self.avaliacao) if self.avaliacao > 0 else c.valor_imovel

    @property
    def desconto_mensal(self) -> Decimal:
        return nominal_de_efetiva(self.desconto_anual_pct) / 1200


def valor_presente(cenario: Cenario, corte: date, taxa_mensal: Decimal) -> Decimal:
    """Soma dos pagamentos com os posteriores ao corte trazidos à data do corte.

    Até o corte todos os caminhos pagam o mesmo, então entram pelo valor nominal. Cada
    pagamento posterior é dividido por (1 + taxa) ** meses desde o corte. Serve para comparar
    prazos diferentes: R$ 1 pago daqui a 20 anos pesa menos que R$ 1 pago no ano que vem.
    """
    total = ZERO
    for l in cenario.linhas:
        if l.data <= corte or taxa_mensal == 0:
            total += l.pagamento
        else:
            total += l.pagamento / (1 + taxa_mensal) ** distancia_meses(corte, l.data)
    return dinheiro(total)


@dataclass(frozen=True)
class OfertaBanco:
    """Uma linha da tabela de bancos: a taxa como divulgada e a forma de operar."""
    nome: str
    indexador: str = "TR"
    taxa_pct: Decimal = ZERO
    tipo_taxa: str = "efetiva"
    prazo_meses: int = 240
    tarifa_mensal: Decimal = Decimal("25.00")
    despesas_financiadas: Decimal = ZERO
    ativo: bool = True
    referencia: str = "Informada por você"
    observacao: str = ""
    fontes: tuple[tuple[str, str], ...] = ()
    sistema: str = "SAC"
    cota_pct: Decimal = Decimal("80")
    prazo_max: int = 420
    sistemas: str = ""          # o que o banco oferece, em texto
    opera: str = ""             # como o banco opera
    fontes_opera: tuple[tuple[str, str], ...] = ()
    confirmado: bool = True     # forma de operar confirmada em página do banco ou norma
    renda_min: Decimal = ZERO   # exigências da linha (zero = não há)
    renda_max: Decimal = ZERO
    imovel_max: Decimal = ZERO
    seguro_mip_pct: Decimal = ZERO  # MIP em % do saldo ao mês, da simulação do banco (zero = estimativa geral)
    seguro_dfi: Decimal = ZERO      # DFI mensal em reais, da simulação do banco

    @property
    def seguro_proprio(self) -> bool:
        return self.seguro_mip_pct > 0 or self.seguro_dfi > 0

    @property
    def seguro_descrito(self) -> str:
        if not self.seguro_proprio:
            return "Seguro pela estimativa geral de Meu contrato."
        return (f"Seguro da simulação do banco: MIP de {pct_br(self.seguro_mip_pct, 4)} do saldo ao mês "
                f"+ DFI de {reais(self.seguro_dfi)} por mês.")

    @property
    def nominal_pct(self) -> Decimal:
        """Taxa nominal anual usada no cálculo mensal."""
        return nominal_de_efetiva(self.taxa_pct) if self.tipo_taxa == "efetiva" else decimal(self.taxa_pct)

    @property
    def efetiva_pct(self) -> Decimal:
        return decimal(self.taxa_pct) if self.tipo_taxa == "efetiva" else efetiva_de_nominal(self.taxa_pct)

    @property
    def taxa_descrita(self) -> str:
        return f"{pct_br(self.taxa_pct)} {self.tipo_taxa}"

    @property
    def resumo(self) -> str:
        return f"{self.indexador} + {self.taxa_descrita} · {self.sistema} · {self.prazo_meses} meses · cota de {self.cota_pct:.0f}%"

    def validar(self):
        if not str(self.nome).strip() or "/" in str(self.nome):
            raise ValueError("Informe o nome do banco ou da linha, sem barras.")
        if self.indexador not in INDEXADORES:
            raise ValueError(f"{self.nome}: indexador desconhecido.")
        if self.sistema not in SISTEMAS:
            raise ValueError(f"{self.nome}: o sistema deve ser SAC ou Price.")
        if self.tipo_taxa not in ("efetiva", "nominal"):
            raise ValueError(f"{self.nome}: informe se a taxa é efetiva ou nominal.")
        if not ZERO <= decimal(self.taxa_pct) <= 100:
            raise ValueError(f"{self.nome}: a taxa anual deve estar entre 0% e 100%.")
        if not ZERO <= decimal(self.cota_pct) <= 100:
            raise ValueError(f"{self.nome}: a cota deve estar entre 0% e 100% (zero para não limitar).")
        if not ZERO <= decimal(self.seguro_mip_pct) <= 1 or decimal(self.seguro_dfi) < 0:
            raise ValueError(f"{self.nome}: seguro informado fora da faixa esperada (MIP de até 1% do saldo ao mês).")
        if type(self.prazo_meses) is not int or not 1 <= self.prazo_meses <= 420:
            raise ValueError(f"{self.nome}: o prazo deve ser de 1 a 420 meses.")
        for valor in (self.tarifa_mensal, self.despesas_financiadas):
            if decimal(valor) < 0 or dinheiro(valor) != valor:
                raise ValueError(f"{self.nome}: use valores não negativos com até dois decimais.")

    def banco(self, modelo: Banco) -> Banco:
        """Configuração do motor. Do `modelo` vêm o corte e o modelo de seguro, iguais para todos."""
        banco = replace(modelo, instituicao=self.nome, indexador=self.indexador, sistema=self.sistema,
                        cota_pct=decimal(self.cota_pct), nominal_anual_pct=self.nominal_pct,
                        tarifa_mensal=self.tarifa_mensal, despesas_financiadas=self.despesas_financiadas,
                        prazo_meses=self.prazo_meses)
        if self.seguro_proprio:  # o seguro informado para este banco substitui a estimativa geral
            banco = replace(banco, seguro_modo="por_banco", mip_taxa_mensal=self.seguro_mip_pct / 100,
                            dfi_estimado=dinheiro(self.seguro_dfi))
        return banco


def seguro_da_simulacao(mip, dfi, financiado) -> tuple[Decimal, Decimal]:
    """Converte o que o simulador do banco mostra (MIP e DFI em reais, para um valor financiado)
    em MIP como % do saldo ao mês e DFI mensal fixo."""
    financiado = decimal(financiado)
    if financiado <= 0:
        raise ValueError("Informe o valor financiado na simulação do seguro.")
    return ((decimal(mip) / financiado * 100).quantize(Decimal("0.000001"), rounding=ROUND_HALF_UP), dinheiro(dfi))


def seguros_pesquisados() -> list[dict]:
    """Seguros já obtidos em simulações oficiais, no formato da tabela de seguros."""
    return [{"Banco / linha": t["nome"], "MIP na simulação (R$)": float(t["seguro"]["mip"]),
             "DFI na simulação (R$)": float(t["seguro"]["dfi"]),
             "Valor financiado na simulação (R$)": float(t["seguro"]["financiado"])} for t in TAXAS_BANCOS if t.get("seguro")]


def ofertas_pesquisadas(prazo: int = 240, despesas=Decimal("5000.00")) -> tuple[OfertaBanco, ...]:
    """Bancos pesquisados em TAXAS_BANCOS_PESQUISA, com taxa e forma de operar.

    Tarifa de R$ 25,00 é a tarifa de administração da norma do SFH. As despesas financiadas
    não foram pesquisadas banco a banco: partem do mesmo valor para todos.
    """
    return tuple(OfertaBanco(
        nome=t["nome"], indexador=t["indexador"], taxa_pct=Decimal(t["taxa"]), tipo_taxa=t["tipo"],
        prazo_meses=min(prazo, t.get("prazo_max", 420)), tarifa_mensal=Decimal("25.00"),
        despesas_financiadas=dinheiro(despesas), ativo=t.get("ativo", True), referencia=t["referencia"],
        observacao=t["observacao"], fontes=t["fontes"], sistema=t.get("sistema", "SAC"),
        cota_pct=Decimal(t.get("cota", "80")), prazo_max=t.get("prazo_max", 420), sistemas=t.get("sistemas", ""),
        opera=t.get("opera", ""), fontes_opera=t.get("fontes_opera", ()), confirmado=t.get("confirmado", True),
        renda_min=Decimal(t.get("renda_min", "0")), renda_max=Decimal(t.get("renda_max", "0")),
        imovel_max=Decimal(t.get("imovel_max", "0")),
        seguro_mip_pct=seguro_da_simulacao(**t["seguro"])[0] if t.get("seguro") else ZERO,
        seguro_dfi=seguro_da_simulacao(**t["seguro"])[1] if t.get("seguro") else ZERO) for t in TAXAS_BANCOS)


def _unico(nome: str, usados: set[str]) -> str:
    base, n, atual = nome, 2, nome
    while atual in usados or atual == "Construtora":
        atual = f"{base} ({n})"
        n += 1
    usados.add(atual)
    return atual


def alertas_da_oferta(c: Contrato, oferta: OfertaBanco, prazo: int, primeira_prestacao: Decimal,
                      complemento: Decimal, perfil: Perfil | None) -> list[str]:
    """Pontos que podem impedir ou mudar a contratação neste banco. Não substitui a análise de crédito."""
    alertas = []
    if complemento > 0:
        alertas.append(f"Cota de {oferta.cota_pct:.0f}%: faltam {reais(complemento)} para pagar à vista no repasse")
    if prazo > oferta.prazo_max:
        alertas.append(f"Prazo de {prazo} meses acima do máximo do banco ({oferta.prazo_max})")
    if oferta.imovel_max and c.valor_imovel > oferta.imovel_max:
        alertas.append(f"Imóvel acima do teto da linha ({reais(oferta.imovel_max)})")
    if perfil is None:
        return alertas
    if perfil.idade and perfil.idade * 12 + prazo > LIMITE_IDADE_MESES:
        maximo = max(0, LIMITE_IDADE_MESES - perfil.idade * 12)
        alertas.append(f"Idade + prazo passa de 80 anos e 6 meses; prazo máximo de {maximo} meses")
    if perfil.renda > 0:
        if primeira_prestacao > perfil.renda * COMPROMETIMENTO_RENDA:
            alertas.append(f"1ª prestação é {pct_br(primeira_prestacao / perfil.renda * 100, 1)} da renda (limite usual de 30%)")
        if oferta.renda_max and perfil.renda > oferta.renda_max:
            alertas.append(f"Renda acima do teto da linha ({reais(oferta.renda_max)})")
        if oferta.renda_min and perfil.renda < oferta.renda_min:
            alertas.append(f"Renda abaixo do piso da linha ({reais(oferta.renda_min)}); veja as faixas de menor renda")
    elif oferta.renda_max:
        alertas.append(f"Linha com teto de renda familiar de {reais(oferta.renda_max)}; informe a renda para conferir")
    return alertas


def comparar_bancos(c: Contrato, modelo: Banco, indices: Indices, ofertas,
                    mesmo_termino: bool = False, perfil: Perfil | None = None,
                    ordenar: str = "total", falhas: list | None = None) -> list[dict]:
    """Construtora × todos os bancos marcados, com o MESMO saldo de quitação no corte.

    Cada banco soma as próprias despesas financiadas, usa seu sistema (SAC ou Price), seu
    indexador e, se `perfil` pedir, sua cota máxima sobre a avaliação. `ordenar` é "total"
    (soma nominal) ou "vp" (valor presente). Bancos que não puderem ser simulados vão para `falhas`.
    """
    validar_comparador(c); modelo.validar(); indices.validar()
    if perfil is not None:
        perfil.validar()
    estado = estado_da_divida(c, indices, modelo.apos_parcela)
    construtora = simular_construtora(c, indices)
    avaliacao = perfil.avaliacao_usada(c) if perfil is not None else None
    desconto = perfil.desconto_mensal if perfil is not None else ZERO
    vp_construtora = valor_presente(construtora, estado.data, desconto)

    def linha(nome, cs, oferta=None, ordem=-1):
        futuro = valores_mensais(cs, estado.data)
        # Banco: prestações do financiamento. Construtora: mensais finais ainda não pagas no corte.
        banco = [l for l in cs.linhas if (eh_banco(l) if oferta else l.fase == "Mensal final" and l.data > estado.data)]
        primeira = banco[0].pagamento if banco else (futuro[0]["Pagamento"] if futuro else ZERO)
        prazo = cs.parcelas_banco if oferta else c.meses_pos - modelo.apos_parcela
        vp = valor_presente(cs, estado.data, desconto)
        return {
            "opcao": nome, "tipo": "Banco" if oferta else "Construtora", "ordem": ordem,
            "indexador": oferta.indexador if oferta else "INCC / IPCA",
            "sistema": oferta.sistema if oferta else "Juros simples",
            "taxa_informada": oferta.taxa_descrita if oferta else
                f"{pct_br(c.juros_simples_pos_mensal * 100)} a.m. simples",
            "nominal_pct": oferta.nominal_pct if oferta else ZERO,
            "efetiva_pct": oferta.efetiva_pct if oferta else ZERO,
            "prazo": prazo, "credito": cs.saldo_financiado if oferta else ZERO,
            "complemento": cs.complemento_a_vista,
            "credito_sobre_preco": (cs.saldo_financiado / c.valor_imovel) if oferta else ZERO,
            "total": cs.total, "economia": construtora.total - cs.total,
            "valor_presente": vp, "economia_vp": vp_construtora - vp,
            "primeira_prestacao": primeira,
            "maior_mes_pos": max((x["Pagamento"] for x in futuro), default=ZERO),
            "ultima_prestacao": banco[-1].pagamento if banco else (futuro[-1]["Pagamento"] if futuro else ZERO),
            "total_pos": sum((x["Pagamento"] for x in futuro), ZERO),
            "juros_pos": sum((x["Juros"] for x in futuro), ZERO),
            "correcao_pos": sum((x["Correção"] for x in futuro), ZERO),
            "seguros_tarifas_pos": sum((x["Seguros"] + x["Custos"] for x in futuro), ZERO),
            "termino": cs.linhas[-1].data,
            "referencia": oferta.referencia if oferta else "Contrato informado",
            "alertas": alertas_da_oferta(c, oferta, prazo, primeira, cs.complemento_a_vista, perfil) if oferta else [],
            "cenario": cs, "oferta": oferta,
        }

    resultado = [linha("Construtora", construtora)]
    usados: set[str] = set()
    for ordem, oferta in enumerate(ofertas):
        if not oferta.ativo:
            continue
        nome = _unico(str(oferta.nome).strip(), usados)
        oferta = replace(oferta, nome=nome)
        try:
            oferta.validar()
            prazo = c.meses_pos - modelo.apos_parcela if mesmo_termino else oferta.prazo_meses
            cs = _transferir_estado(c, oferta.banco(modelo), indices, estado, prazo, nome, avaliacao)
        except ValueError as exc:
            if falhas is None:
                raise
            falhas.append(str(exc))
            continue
        resultado.append(linha(nome, cs, oferta, ordem))
    chave = "valor_presente" if ordenar == "vp" else "total"
    resultado.sort(key=lambda r: (r[chave], r["tipo"] != "Construtora", r["opcao"]))
    for posicao, r in enumerate(resultado, 1):
        r["posicao"] = posicao
    return resultado


def ranking_exportavel(ranking: list[dict]) -> list[dict]:
    return [{
        "Posição": r["posicao"], "Opção": r["opcao"], "Indexador": r["indexador"], "Sistema": r["sistema"],
        "Taxa informada": r["taxa_informada"],
        "Taxa nominal usada no cálculo (% a.a.)": r["nominal_pct"],
        "Taxa efetiva equivalente (% a.a.)": r["efetiva_pct"],
        "Prazo após o repasse (meses)": r["prazo"], "Crédito no banco (R$)": r["credito"],
        "À vista no repasse (R$)": r["complemento"],
        "Soma total da compra (R$)": r["total"], "Economia frente à construtora (R$)": r["economia"],
        "Valor presente no corte (R$)": r["valor_presente"], "Economia em valor presente (R$)": r["economia_vp"],
        "Primeira prestação (R$)": r["primeira_prestacao"], "Maior mês após o repasse (R$)": r["maior_mes_pos"],
        "Última prestação (R$)": r["ultima_prestacao"], "Pago após o repasse (R$)": r["total_pos"],
        "Juros após o repasse (R$)": r["juros_pos"], "Correção paga após o repasse (R$)": r["correcao_pos"],
        "Seguros, tarifas e despesas após o repasse (R$)": r["seguros_tarifas_pos"],
        "Último desembolso": r["termino"].isoformat(), "Origem da taxa": r["referencia"],
        "Pontos de atenção": "; ".join(r["alertas"]),
    } for r in ranking]


def parcelas_multibancos(ranking: list[dict], corte: date) -> list[dict]:
    """Desembolso de cada opção, mês a mês, depois do corte."""
    mapas = {r["opcao"]: {x["Mês"]: x["Pagamento"] for x in valores_mensais(r["cenario"], corte)} for r in ranking}
    meses = sorted(set().union(*(m.keys() for m in mapas.values())))
    return [{"Mês": d, **{nome: mapa.get(d, ZERO) for nome, mapa in mapas.items()}} for d in meses]


def exportar_multibancos_xlsx(c, b, ix, ranking, corte, origem="Projeções", mesmo_termino=False, perfil=None):
    """Ranking, parcelas mês a mês, taxas com fontes e o cronograma de cada banco."""
    buffer = io.BytesIO()
    wb = xlsxwriter.Workbook(buffer, {"in_memory": True, "strings_to_formulas": False, "strings_to_urls": False})
    wb.set_properties({"title": "Comparação multibancos", "comments": "Estimativa. Taxas mínimas divulgadas; confirme na proposta de cada banco."})
    base = {"font_name": "Helvetica Neue", "font_size": 10, "valign": "vcenter"}
    texto = wb.add_format({**base, "align": "left"})
    quebra = wb.add_format({**base, "align": "left", "text_wrap": True, "valign": "top"})
    titulo = wb.add_format({**base, "font_size": 14, "bold": True, "font_color": "#46377D", "bottom": 1, "bottom_color": "#CEC7E4"})
    cab = wb.add_format({**base, "bold": True, "bg_color": "#F2F2F2", "align": "center", "text_wrap": True})
    nota = wb.add_format({**base, "italic": True, "font_color": "#666666"})
    moeda = wb.add_format({**base, "num_format": '"R$" #,##0.00;[Red]-"R$" #,##0.00;"-"', "align": "right"})
    numero = wb.add_format({**base, "num_format": "0", "align": "right"})
    pct = wb.add_format({**base, "num_format": '0.0000"%"', "align": "right"})
    pct_indice = wb.add_format({**base, "num_format": "0.0000%", "align": "right"})
    datafmt = wb.add_format({**base, "num_format": "dd/mm/yyyy", "align": "center"})
    mesfmt = wb.add_format({**base, "num_format": "mmm/yyyy", "align": "center"})
    link = wb.add_format({**base, "font_color": "#0563C1", "underline": True})

    def folha(nome, nome_longo, headers, larguras, subtitulo=""):
        ws = wb.add_worksheet(nome)
        ws.hide_gridlines(2)
        ws.set_column(0, 0, 2)
        for i, largura in enumerate(larguras, 1):
            ws.set_column(i, i, largura)
        ws.write_string(1, 1, nome_longo, titulo)
        for col in range(2, len(headers) + 1):
            ws.write_blank(1, col, None, titulo)
        ws.write_string(3, 1, subtitulo, nota)
        ws.set_row(1, 22)
        ws.set_row(5, 32)
        for j, h in enumerate(headers, 1):
            ws.write_string(5, j, h, cab)
        ws.set_landscape()
        ws.fit_to_pages(1, 0)
        ws.repeat_rows(0, 5)
        ws.freeze_panes(6, 2)
        return ws

    def celula(ws, row, col, value, fmt=None):
        if isinstance(value, date):
            ws.write_datetime(row, col, datetime.combine(value, datetime.min.time()), fmt or datafmt)
        elif isinstance(value, (Decimal, float, int)) and not isinstance(value, bool):
            ws.write_number(row, col, float(value), fmt or moeda)
        else:
            ws.write_string(row, col, str(value), fmt or texto)

    criterio = "mesmo término da construtora" if mesmo_termino else "prazo de cada banco"
    contexto = (f"Repasse após {b.apos_parcela} mensais finais (corte em {corte:%d/%m/%Y}); {criterio}. "
                f"Projeções mensais: INCC {ix.incc_mensal * 100:.4f}% · IPCA {ix.ipca_mensal * 100:.4f}% · TR {ix.tr_mensal * 100:.4f}%. {origem}."
                + (f" Valor presente a {pct_br(perfil.desconto_anual_pct)} a.a.; cota {'aplicada sobre ' + reais(perfil.avaliacao_usada(c)) if perfil.aplicar_cota else 'não aplicada'}." if perfil else ""))
    registros = ranking_exportavel(ranking)
    colunas = list(registros[0])
    ws = folha("Ranking", "Ranking multibancos pela soma total da compra", colunas,
               [10, 28, 13, 13, 20, 16, 16, 13, 18, 17, 20, 20, 20, 20, 17, 18, 17, 19, 18, 19, 21, 15, 46, 70], contexto)
    for i, registro in enumerate(registros, 6):
        for j, coluna in enumerate(colunas, 1):
            valor = registro[coluna]
            if coluna == "Último desembolso":
                celula(ws, i, j, date.fromisoformat(valor))
            elif "(% a.a.)" in coluna:
                celula(ws, i, j, valor, pct)
            elif coluna in ("Posição", "Prazo após o repasse (meses)"):
                celula(ws, i, j, valor, numero)
            else:
                celula(ws, i, j, valor)
    ws.autofilter(5, 1, len(registros) + 5, len(colunas))

    parcelas = parcelas_multibancos(ranking, corte)
    nomes = [r["opcao"] for r in ranking]
    ws = folha("Parcelas mensais", "Desembolso de cada opção depois do repasse", ["Mês"] + nomes,
               [14] + [22] * len(nomes), "Inclui prestação, seguros, tarifa e despesas separadas no mês do vencimento. Zero: opção já quitada.")
    for i, linha in enumerate(parcelas, 6):
        celula(ws, i, 1, linha["Mês"], mesfmt)
        for j, nome in enumerate(nomes, 2):
            celula(ws, i, j, linha[nome])
    fim = len(parcelas) + 6
    ws.write_string(fim, 1, "TOTAL", cab)
    for j in range(2, len(nomes) + 2):
        letra = xlsxwriter.utility.xl_col_to_name(j)
        ws.write_formula(fim, j, f"=SUM({letra}7:{letra}{fim})", moeda,
                         float(sum((l[nomes[j - 2]] for l in parcelas), ZERO)))

    ws = folha("Taxas e fontes", "Taxas usadas, tipo de taxa e fontes",
               ["Banco / linha", "Indexador", "Taxa informada (% a.a.)", "Tipo", "Nominal usada no cálculo (% a.a.)",
                "Efetiva equivalente (% a.a.)", "Origem / data de referência", "Observações", "Fontes",
                "Sistema simulado", "Sistemas que o banco oferece", "Cota usada (% da avaliação)", "Prazo máximo (meses)", "Como o banco opera"],
               [28, 13, 15, 11, 17, 17, 44, 90, 70, 12, 26, 14, 12, 110],
               f"Pesquisa de taxas em {TAXAS_BANCOS_PESQUISA}. São taxas mínimas; a proposta individual pode ser maior.")
    row = 6
    for r in sorted((x for x in ranking if x["oferta"]), key=lambda x: x["ordem"]):
        o = r["oferta"]
        valores = [o.nome, o.indexador, o.taxa_pct, o.tipo_taxa.capitalize(), o.nominal_pct, o.efetiva_pct,
                   o.referencia, (o.observacao + " " + o.seguro_descrito).strip()]
        for j, v in enumerate(valores, 1):
            celula(ws, row, j, v, pct if j in (3, 5, 6) else quebra if j in (7, 8) else None)
        todas = tuple(o.fontes) + tuple(o.fontes_opera)
        for extra, (rotulo, url) in enumerate(todas):
            ws.write_url(row + extra, 9, url, link, rotulo)
        celula(ws, row, 10, o.sistema)
        celula(ws, row, 11, o.sistemas or "Informado por você")
        celula(ws, row, 12, o.cota_pct, numero)
        celula(ws, row, 13, o.prazo_max, numero)
        celula(ws, row, 14, (o.opera + ("" if o.confirmado else " [não confirmado em página do banco]")) or "—", quebra)
        row += max(1, len(todas))
    row += 2
    ws.write_string(row, 1, "Como ler", cab)
    for k, frase in enumerate([
        "Efetiva → nominal: mensal = (1 + efetiva) ^ (1/12) − 1; nominal anual = 12 × mensal. A taxa mensal incide sobre o saldo corrigido.",
        REGRAS_GERAIS,
        "Todos os bancos partem do mesmo saldo de quitação no corte; cada um soma as próprias despesas financiadas.",
        "Seguros: estimativa geral de Meu contrato, salvo nos bancos com seguro da própria simulação (indicado nas observações). MIP e DFI reais variam por banco, idade e apólice.",
        f"Índices do BCB incorporados até {HISTORICO_BCB_ULTIMO['IPCA']} (INCC e IPCA) e {HISTORICO_BCB_ULTIMO['TR']} (TR); consulta em {HISTORICO_BCB_CONSULTA}.",
    ], row + 1):
        ws.write_string(k, 1, frase, texto)

    usados_abas = {"ranking", "parcelas mensais", "taxas e fontes"}
    for r in sorted((x for x in ranking if x["oferta"]), key=lambda x: x["ordem"]):
        bruto = "".join("-" if ch in "[]:*?/\\'" else ch for ch in r["opcao"])[:28].strip() or "Banco"
        aba, n = bruto, 2
        while aba.lower() in usados_abas:
            aba = f"{bruto[:25]} {n}"
            n += 1
        usados_abas.add(aba.lower())
        headers = ["Vencimento", "Parcela", "Amortização base", "Correção paga", "Juros", "Seguros", "Tarifa",
                   "Prestação total", "Saldo inicial", "Correção gerada", "Saldo final", "Índice", "Taxa do índice", "Origem do índice"]
        ws = folha(aba, f"{r['opcao']} — cronograma do banco", headers,
                   [14, 9, 18, 17, 16, 14, 12, 18, 19, 17, 19, 13, 14, 24],
                   f"{r['indexador']} + {r['nominal_pct']:.4f}% a.a. nominal ({r['efetiva_pct']:.4f}% efetiva) · {r['sistema']} · {r['prazo']} meses · crédito de {reais(r['credito'])}"
                   + (f" · {reais(r['complemento'])} à vista no repasse" if r['complemento'] else ""))
        banco = [l for l in r["cenario"].linhas if eh_banco(l)]
        for i, l in enumerate(banco, 6):
            valores = [l.data, l.numero, l.base, l.correcao_paga, l.juros, l.seguros, l.tarifas, l.pagamento,
                       l.saldo_inicial, l.correcao_gerada, l.saldo_final, l.indice, l.taxa_indice, l.origem]
            for j, v in enumerate(valores, 1):
                if j == 8:
                    ws.write_formula(i, j, f"=SUM(D{i + 1}:H{i + 1})", moeda, float(l.pagamento))
                else:
                    celula(ws, i, j, v, numero if j == 2 else pct_indice if j == 13 else None)
        fim = len(banco) + 6
        ws.write_string(fim, 1, "TOTAL", cab)
        ws.write_formula(fim, 8, f"=SUM(I7:I{fim})", moeda, float(sum((l.pagamento for l in banco), ZERO)))
    wb.close()
    return buffer.getvalue()


def exportar_xlsx(c, b, ix, cenarios, estudo=None, restricoes=None, origem="Projeções"):
    """Exportação de resultados com valores numéricos, datas e totais auditáveis.

    O cálculo da simulação é feito no aplicativo. Este XLSX registra seus resultados.
    As somas e comparações são fórmulas ligadas aos cronogramas exportados.
    """
    buffer = io.BytesIO()
    wb = xlsxwriter.Workbook(buffer, {"in_memory": True, "strings_to_formulas": False, "strings_to_urls": False})
    wb.set_properties({"title": "Comparação de financiamento", "comments": "Estimativa mensal. Recalcule no aplicativo ao alterar os parâmetros."})
    base = {"font_name": "Helvetica Neue", "font_size": 10, "valign": "vcenter"}
    normal = wb.add_format(base)
    texto = wb.add_format({**base, "align": "left"})
    titulo = wb.add_format({**base, "font_size": 14, "bold": True, "font_color": "#46377D", "bottom": 1, "bottom_color": "#CEC7E4"})
    cab = wb.add_format({**base, "bold": True, "bg_color": "#F2F2F2", "align": "center", "text_wrap": True})
    nota = wb.add_format({**base, "italic": True, "font_color": "#666666"})
    moeda = wb.add_format({**base, "num_format": '"R$" #,##0.00;[Red]("R$" #,##0.00);"-"', "align": "right"})
    totalfmt = wb.add_format({**base, "bold": True, "top": 1, "num_format": '"R$" #,##0.00;[Red]("R$" #,##0.00);"-"', "align": "right"})
    numero = wb.add_format({**base, "num_format": "0", "align": "right"})
    datafmt = wb.add_format({**base, "num_format": "dd/mm/yyyy", "align": "center"})
    mesfmt = wb.add_format({**base, "num_format": "mmm/yyyy", "align": "center"})
    pct = wb.add_format({**base, "num_format": "0.0000%", "align": "right"})
    entradafmt = wb.add_format({**base, "font_color": "#0000FF", "align": "right"})
    fontefmt = wb.add_format({**base, "font_color": "#0563C1", "underline": True})

    def folha(nome, nome_longo, headers, larguras):
        ws = wb.add_worksheet(nome)
        ws.hide_gridlines(2)
        ws.set_default_row(14)
        ws.set_column(0, 0, 2)
        for i, largura in enumerate(larguras, 1):
            ws.set_column(i, i, largura, normal)
        ws.write_string(1, 1, nome_longo, titulo)
        for col in range(2, len(headers) + 1):
            ws.write_blank(1, col, None, titulo)
        ws.write_string(2, 1, nome, nota)
        ws.set_row(1, 22)
        ws.set_row(5, 30)
        for j, h in enumerate(headers, 1):
            ws.write_string(5, j, h, cab)
        ws.set_landscape()
        ws.fit_to_pages(1, 0)
        ws.set_margins(.25, .25, .25, .25)
        ws.repeat_rows(0, 5)
        return ws

    def celula(ws, row, col, value, fmt=None):
        if isinstance(value, date):
            ws.write_datetime(row, col, datetime.combine(value, datetime.min.time()), fmt or datafmt)
        elif isinstance(value, (Decimal, float, int)) and not isinstance(value, bool):
            ws.write_number(row, col, float(value), fmt or moeda)
        else:
            ws.write_string(row, col, str(value), fmt or texto)

    resumo_ws = folha("Resumo", "Comparação dos custos estimados", ["Indicador", "Construtora", f"{b.instituicao} mesmo término", f"{b.instituicao} prazo escolhido"], [39, 23, 23, 24])
    resumo_ws.freeze_panes(6, 2)
    resumo_ws.write_string(4, 1, "Estimativa nominal. As abas registram os parâmetros e as parcelas desta simulação.", nota)
    plano_ws = folha("Parcelas mensais", "Planejamento dos pagamentos mês a mês", ["Mês", "Construtora (R$)", f"{b.instituicao} mesmo término (R$)", f"{b.instituicao} prazo escolhido (R$)", "Período"], [16, 24, 27, 28, 23])
    plano_ws.write_string(4, 1, "Inclui mensalidades, reforços e despesas nas respectivas datas. Histórico também é simulado.", nota)
    nomes = {"construtora": "Construtora", "banco_referencia": "Banco mesmo prazo", "banco_escolhido": "Banco prazo escolhido",
             "banco_compra_referencia": "Banco compra 100", "banco_compra": "Banco desde compra"}
    limites_raw = {}
    for chave, cs in cenarios.items():
        nome = nomes[chave]
        headers = ["Data", "Fase", "Parcela", "Base amortizada", "Correção paga", "Juros", "Seguros", "Outros custos", "Pagamento total", "Saldo inicial", "Correção gerada", "Saldo final", "Índice", "Taxa do índice", "Origem do índice"]
        ws = folha(nome, cs.nome, headers, [16, 30, 10, 19, 19, 19, 18, 19, 21, 21, 21, 21, 12, 17, 24])
        for i, l in enumerate(cs.linhas, 6):
            valores = [l.data, l.fase, l.numero, l.base, l.correcao_paga, l.juros, l.seguros,
                       l.tarifas, l.pagamento, l.saldo_inicial, l.correcao_gerada, l.saldo_final,
                       l.indice, l.taxa_indice, l.origem]
            for j, v in enumerate(valores, 1):
                if j == 9:
                    ws.write_formula(i, j, f"=SUM(E{i+1}:I{i+1})", moeda, float(l.pagamento))
                else:
                    celula(ws, i, j, v, numero if j == 3 else pct if j == 14 else None)
        fim = len(cs.linhas) + 6
        ws.write_string(fim, 1, "TOTAL DESEMBOLSADO", cab)
        ws.write_formula(fim, 9, f"=SUM(J7:J{fim})", totalfmt, float(cs.total))
        ws.autofilter(5, 1, fim - 1, 15)
        ws.freeze_panes(6, 4)
        limites_raw[chave] = fim

    e = estado_da_divida(c, ix, b.apos_parcela)
    parametros = folha("Parâmetros", "Parâmetros registrados nesta estimativa", ["Parâmetro", "Valor", "Origem / significado"], [49, 28, 86])
    parametros.write_string(4, 1, "Para alterar hipóteses, recalcule no aplicativo e exporte novamente.", nota)
    prm = [
        ("Preço do imóvel", c.valor_imovel, "Informado pelo usuário"),
        ("Entrada", c.entrada, "Informada pelo usuário"),
        ("Crédito bancário no momento escolhido", cenarios["banco_referencia"].saldo_financiado, "Saldo corrigido + juros decorridos + despesas financiadas, limitado pela cota do banco"),
        ("Data de corte", e.data, "Pagamentos anteriores permanecem no histórico"),
        ("Primeira mensal bancária", vencimento(c.primeira_pos, b.apos_parcela), "Primeiro vencimento após o repasse"),
        ("Taxa nominal anual do banco", b.nominal_anual_pct / 100, "Taxa usada no cálculo mensal; a efetiva equivalente está na tela de bancos"),
        ("INCC mensal projetado", ix.incc_mensal, "Hipótese de projeção"),
        ("IPCA mensal projetado", ix.ipca_mensal, "Hipótese de projeção"),
        ("Juros simples mensais da construtora", c.juros_simples_pos_mensal, "Taxa por mês transcorrido"),
        ("Prazo bancário escolhido", b.prazo_meses, "Meses"),
        ("Parcelas pós-chaves da construtora", c.meses_pos, "Sempre 100"),
        ("Despesas financiadas", b.despesas_financiadas, "Padrão sugerido da cotação; confira eventuais sobreposições"),
        ("Tarifa mensal do banco", b.tarifa_mensal, "Padrão sugerido da cotação"),
        ("Modelo do seguro bancário", b.seguro_modo, "Estimado: MIP proporcional ao saldo e DFI proporcional ao imóvel, sem faixa etária individual; igual para todos os bancos"),
        ("Parte fixa mensal do seguro bancário", b.dfi_estimado, "Aproximação do DFI; origem: parcela fixa presumida de 69,14 para imóvel de 460 mil"),
        ("Marco dos juros", c.data_habite_se or c.primeira_pos, "Previsão mensal ou mês efetivo informado"),
        ("Seguro mensal da construtora", c.seguro_mensal_construtora, "Zero significa não incluído"),
        ("Origem dos índices", origem, "Meses sem histórico usam projeções"),
        ("TR mensal projetada", ix.tr_mensal, "Hipótese de projeção; usada por bancos corrigidos pela TR"),
        ("Indexador do banco", b.indexador, "Índice que corrige o saldo devedor no banco"),
        ("Banco analisado", b.instituicao, "Linha escolhida na tabela de bancos"),
        ("Sistema de amortização", b.sistema, "SAC: amortização constante; Price: prestação recalculada"),
        ("Cota máxima do banco (% da avaliação)", b.cota_pct, "Zero: cota não aplicada"),
        ("Complemento à vista no repasse", cenarios["banco_referencia"].complemento_a_vista, "Parte do saldo que a cota do banco não cobre"),
    ]
    for row, (rotulo, valor, src) in enumerate(prm, 6):
        parametros.write_string(row, 1, rotulo, texto)
        formato = pct if row in [11, 12, 13, 14, 24] else numero if row in [15, 16, 28] else None
        celula(parametros, row, 2, valor, formato)
        parametros.write_string(row, 3, src, texto)
    row = len(prm) + 8
    parametros.write_string(row, 1, "Referência dos valores padrão", cab)
    parametros.write_string(row + 1, 1, "Cotação de referência do seguro", texto)
    parametros.write_string(row + 1, 3, "Proposta do Inter: crédito de 350 mil; seguro inicial 147,85; tarifa 25; despesas 5 mil. Base da estimativa de seguro de todos os bancos.", texto)
    for j, (rotulo, url) in enumerate(FONTES_INTER.items(), row + 3):
        parametros.write_string(j, 1, rotulo, texto)
        parametros.write_url(j, 3, url, fontefmt, "Explicação publicada pelo Inter")
    r = row + len(FONTES_INTER) + 5
    parametros.write_string(r, 1, "Calendário e hipóteses complementares", cab)
    complementos = [
        ("Assinatura", c.assinatura), ("Primeiro vencimento", c.primeira_parcela),
        ("Primeira das 100 parcelas", c.primeira_pos), ("Vencimento das chaves", c.chaves),
        ("Início da correção", c.inicio_correcao),
        ("Ordem da correção", c.ordem_correcao + " dos pagamentos"),
        ("Hipótese de quitação", "Principal corrigido e juros já decorridos" if c.hipotese_quitacao == "juros_decorridos" else "Principal corrigido"),
        ("Defasagem INCC construtora", ix.defasagem_incc if ix.defasagem_incc is not None else ix.defasagem),
        ("Defasagem IPCA construtora", ix.defasagem),
        ("Defasagem IPCA banco", ix.defasagem_banco if ix.defasagem_banco is not None else ix.defasagem),
        ("Defasagem TR banco", ix.defasagem_tr),
        ("Limitar índice negativo a zero", "Sim" if ix.piso_zero else "Não"),
        ("Coeficiente estimado MIP mensal", Decimal("78.71") / Decimal("350000")),
        ("Entrada no exercício desde a compra", b.entrada_compra),
    ]
    for i, (rotulo, valor) in enumerate(complementos, r + 1):
        parametros.write_string(i, 1, rotulo, texto)
        formato = numero if "Defasagem" in rotulo else pct if "Coeficiente" in rotulo else None
        celula(parametros, i, 2, valor, formato)
    r += len(complementos) + 3
    parametros.write_string(r, 1, "Reforços e chaves em valores originais", cab)
    for extra in c.extras:
        r += 1
        parametros.write_string(r, 1, extra.descricao, texto)
        celula(parametros, r, 2, extra.valor)
        dia = c.chaves if extra.tipo == "chaves" else vencimento(c.primeira_parcela, c.parcelas_entrada + extra.mes_pre - 1)
        celula(parametros, r, 3, dia)
    r += 3
    parametros.write_string(r, 1, "Despesas separadas do financiamento", cab)
    for despesa in c.despesas_programadas:
        r += 1
        parametros.write_string(r, 1, despesa.descricao, texto)
        celula(parametros, r, 2, despesa.valor)
        celula(parametros, r, 3, despesa.data)
    r += 3
    parametros.write_string(r, 1, "Limites usados no estudo de transferência", cab)
    restr = restricoes or RestricoesEstudo()
    for i, (rotulo, valor) in enumerate([
        ("Parcelas já pagas no início do estudo", restr.primeira_parcela),
        ("Máximo mensal antes do repasse; zero = sem limite", restr.limite_mensal_construtora),
        ("Crédito mínimo; zero = sem limite", restr.financiamento_minimo),
    ], r + 1):
        parametros.write_string(i, 1, rotulo, texto)
        celula(parametros, i, 2, valor, numero if i == r + 1 else moeda)
    parametros.freeze_panes(6, 2)

    plano = plano_mensal(cenarios)
    for i, linha in enumerate(plano, 6):
        celula(plano_ws, i, 1, linha["Mês"], mesfmt)
        for j, chave in enumerate(["construtora", "banco_referencia", "banco_escolhido"], 2):
            nome, fim = nomes[chave], limites_raw[chave]
            valor = linha[["Construtora (R$)", "Banco mesmo término (R$)", "Banco prazo escolhido (R$)"][j-2]]
            formula = f'=SUMIFS(\'{nome}\'!$J$7:$J${fim},\'{nome}\'!$B$7:$B${fim},">="&$B{i+1},\'{nome}\'!$B$7:$B${fim},"<"&EDATE($B{i+1},1))'
            plano_ws.write_formula(i, j, formula, moeda, float(valor))
        plano_ws.write_string(i, 5, linha["Período"], texto)
    fim_plano = len(plano) + 6
    plano_ws.freeze_panes(6, 2)
    plano_ws.autofilter(5, 1, fim_plano - 1, 5)

    # Composição mensal legível em abas próprias. Os componentes vêm dos
    # cronogramas de vencimentos; o total soma só o que é pago no mês.
    abas_composicao = {"construtora": "Mensal construtora",
        "banco_referencia": "Mensal banco mesmo prazo", "banco_escolhido": "Mensal banco escolhido"}
    for chave, aba in abas_composicao.items():
        registros = composicao_mensal(cenarios[chave])
        colunas = list(registros[0])
        ws = folha(aba, "Composição mensal dos pagamentos", colunas, [16, 22, 25, 20, 20, 23, 23, 24])
        ws.write_string(2, 1, cenarios[chave].nome, nota)
        ws.write_string(4, 1, "O total soma base + correção paga + juros + seguros + tarifas e despesas. O saldo não entra na soma.", nota)
        nome, fim = nomes[chave], limites_raw[chave]
        for i, registro in enumerate(registros, 6):
            celula(ws, i, 1, registro["Mês"], mesfmt)
            for j, coluna_raw in enumerate(["E", "F", "G", "H", "I"], 2):
                valor = registro[colunas[j - 1]]
                formula = f'=SUMIFS(\'{nome}\'!${coluna_raw}$7:${coluna_raw}${fim},\'{nome}\'!$B$7:$B${fim},">="&$B{i+1},\'{nome}\'!$B$7:$B${fim},"<"&EDATE($B{i+1},1))'
                ws.write_formula(i, j, formula, moeda, float(valor))
            ws.write_formula(i, 7, f"=SUM(C{i+1}:G{i+1})", moeda, float(registro["Total do mês (R$)"]))
            celula(ws, i, 8, registro["Saldo ao fim do mês (R$)"])
        fim_composicao = len(registros) + 6
        ws.write_string(fim_composicao, 1, "TOTAL DO PERÍODO", cab)
        for j in range(2, 8):
            letra = chr(65 + j)
            total = sum((r[colunas[j - 1]] for r in registros), ZERO)
            ws.write_formula(fim_composicao, j, f"=SUM({letra}7:{letra}{fim_composicao})", totalfmt, float(total))
        ws.freeze_panes(6, 2)
        ws.autofilter(5, 1, fim_composicao - 1, 8)

    rotulos = ["Soma total da compra", "Pagamentos até o corte", "Pagamentos depois do corte", "Acima do preço original",
               "Maior mês do contrato", "Crédito bancário", "Meses no banco", "Primeira mensal bancária", "Último desembolso"]
    for i, rotulo in enumerate(rotulos, 6):
        resumo_ws.write_string(i, 1, rotulo, texto)
    for col, chave in enumerate(["construtora", "banco_referencia", "banco_escolhido"], 2):
        cs, nome, fim = cenarios[chave], nomes[chave], limites_raw[chave]
        antes = sum((l.pagamento for l in cs.linhas if l.data <= e.data), ZERO)
        letra = chr(65 + col)
        formulas = [
            (f"=SUM('{nome}'!J7:J{fim})", cs.total),
            (f'=SUMIFS(\'{nome}\'!J7:J{fim},\'{nome}\'!B7:B{fim},"<="&\'Parâmetros\'!$C$10)', antes),
            (f"={letra}7-{letra}8", cs.total - antes),
            (f"={letra}7-'Parâmetros'!$C$7", cs.total - c.valor_imovel),
            (f"=MAX('Parcelas mensais'!{letra}7:{letra}{fim_plano})", cs.maior_mes),
        ]
        for row, (formula, cache) in enumerate(formulas, 6):
            resumo_ws.write_formula(row, col, formula, totalfmt if row == 6 else moeda, float(cache))
        if cs.parcelas_banco:
            resumo_ws.write_formula(11, col, "='Parâmetros'!$C$9", moeda, float(cs.saldo_financiado))
            resumo_ws.write_formula(12, col, f'=COUNTIF(\'{nome}\'!C7:C{fim},"* / SAC")+COUNTIF(\'{nome}\'!C7:C{fim},"* / Price")', numero, cs.parcelas_banco)
            primeira = next(l.data for l in cs.linhas if eh_banco(l))
            serial = (primeira - date(1899, 12, 30)).days
            resumo_ws.write_formula(13, col, "='Parâmetros'!$C$11", datafmt, serial)
        else:
            resumo_ws.write_number(11, col, 0, moeda)
            resumo_ws.write_number(12, col, 0, numero)
            resumo_ws.write_string(13, col, "—", texto)
        ultima = cs.linhas[-1].data
        resumo_ws.write_formula(14, col, f"=MAX('{nome}'!B7:B{fim})", datafmt, (ultima - date(1899, 12, 30)).days)
    resumo_ws.write_string(17, 1, "Diferença para a construtora", texto)
    resumo_ws.write_formula(17, 3, "=D7-C7", moeda, float(cenarios["banco_referencia"].total - cenarios["construtora"].total))
    resumo_ws.write_formula(17, 4, "=E7-C7", moeda, float(cenarios["banco_escolhido"].total - cenarios["construtora"].total))
    resumo_ws.write_string(20, 1, "Menor soma não significa menor prestação. Os valores futuros dependem dos índices projetados.", nota)

    if estudo is not None:
        ws = folha("Estudo de transferência", "Comparação dos momentos de transferência", ["Critério", "Estratégia", "Parcelas pagas", "Meses no banco", "Crédito", "Saldo para quitar", "Juros decorridos", "Pagamentos anteriores", "Banco futuro", "Custos posteriores", "Total", "Redução frente à construtora", "Primeira bancária", "Maior mês anterior", "Término", "Dentro dos limites", "Restrição"], [32, 23, 15, 16, 21, 21, 21, 23, 23, 22, 23, 25, 21, 23, 16, 18, 48])
        for i, l in enumerate(estudo, 6):
            valores = [l['criterio'], l['acao'], l['apos_parcela'], l['prazo_banco'], l['principal_banco'],
                l['saldo_quitacao_estimado'], l['juros_decorridos_quitacao'], l['pago_construtora'], l['total_banco'],
                l['custos_paralelos_futuros'], l['total'], l['economia_construtora'], l['primeira_prestacao'],
                l['maior_mes_antes_transferir'], date.fromisoformat(l['termino']), 'Sim' if l['elegivel'] else 'Não', l['restricao']]
            for j, v in enumerate(valores, 1):
                if j == 11:
                    ws.write_formula(i, j, f"=SUM(I{i+1}:K{i+1})", moeda, float(v))
                elif j == 12:
                    ws.write_formula(i, j, f"=Resumo!$C$7-L{i+1}", moeda, float(v))
                else:
                    celula(ws, i, j, v, numero if j in [3, 4] else None)
        ws.freeze_panes(6, 5)
        ws.autofilter(5, 1, len(estudo) + 5, 17)
    resumo_ws.activate()
    wb.close()
    return buffer.getvalue()


# INTERFACE STREAMLIT
TELAS = ["1. Meu contrato", "2. Comparar bancos", "3. Detalhar um banco", "4. Parcelas futuras", "5. Quando transferir"]
CAMPOS = """valor_imovel entrada primeira forma_entrada n_entrada mensal_pre meses_pre
valor_adicional data_entrega juros_construtora incc ipca tr janela_medias apos_parcela
seguro_modo seguro_fixo seguro_construtora despesas_construtora
entrada_individual assinatura_manual assinatura habite_manual habite_se entrada_compra_diferente
entrada_banco fonte_indices inicio_estudo limite_mensal credito_minimo modo_multibancos ordem_ranking
banco_analise perfil_avaliacao perfil_renda perfil_idade perfil_cota perfil_desconto""".split()
MODOS_SEGURO = {"Automático pelo imóvel e saldo": "estimado", "Informar valor mensal": "fixo",
                 "Perfil do arquivo anterior": "perfil_pdf"}
ORDENS_RANKING = {"Soma nominal de tudo o que é pago": "total", "Valor presente (compara prazos diferentes)": "vp"}


def moeda_input(rotulo, chave, padrao=0, ajuda=None):
    return st.number_input(rotulo, min_value=0.0,
        value=None if chave in st.session_state or padrao is None else float(padrao),
        step=100.0, format="%.2f", key=chave, help=ajuda)


def percentual(rotulo, chave, padrao=0, minimo=0.0):
    return st.number_input(rotulo, min_value=minimo, max_value=100.0,
        value=None if chave in st.session_state else float(padrao),
        step=0.01, format="%.4f", key=chave)


def inteiro(rotulo, chave, padrao, minimo, maximo, ajuda=None):
    return st.number_input(rotulo, min_value=minimo, max_value=maximo, step=1,
        value=None if chave in st.session_state else padrao, key=chave, help=ajuda)


def data_input(rotulo, chave, padrao, ajuda=None):
    return st.date_input(rotulo, value=None if chave in st.session_state else padrao,
        format="DD/MM/YYYY", key=chave, help=ajuda)


def assinatura_dados(c, b, ix):
    # Decimal("6000") e Decimal("6000.00") representam o mesmo parâmetro.
    dados = {"contrato": asdict(replace(c, data_chaves=c.chaves)), "banco": asdict(b), "indices": asdict(ix)}
    return json.dumps(dados, sort_keys=True, default=lambda v:
        format(v.normalize(), "f") if isinstance(v, Decimal) else serializar(v)).encode("utf-8")


def ofertas_atuais():
    """Bancos válidos da tabela (com os avisos das linhas ignoradas) e seus seguros informados."""
    return ofertas_da_tabela(st.session_state.get("bancos_atual", []), ofertas_pesquisadas(),
                             st.session_state.get("seguros_atual", []))


def perfil_atual() -> Perfil:
    ss = st.session_state
    return Perfil(avaliacao=dinheiro(ss.get("perfil_avaliacao") or 0), renda=dinheiro(ss.get("perfil_renda") or 0),
                  idade=int(ss.get("perfil_idade") or 0), aplicar_cota=bool(ss.get("perfil_cota", True)),
                  desconto_anual_pct=decimal(ss.get("perfil_desconto") or 0))


def calcular(c, modelo, ix, origem, limites=None):
    """Calcula construtora × banco em análise e o estudo de momentos desse banco.

    `modelo` carrega o que é comum a todos os bancos: corte do repasse, modelo de seguro e a
    entrada do exercício desde a compra. Taxa, indexador, sistema, cota, prazo e custos vêm da
    linha escolhida na tabela de bancos.
    """
    validar_comparador(c); modelo.validar(); ix.validar()
    limites = limites or RestricoesEstudo()
    limites.validar(c)
    ofertas, _ = ofertas_atuais()
    if not ofertas:
        raise ValueError("Inclua ao menos um banco válido na tabela de Comparar bancos.")
    perfil = perfil_atual()
    perfil.validar()
    if st.session_state.get("banco_analise") not in [o.nome for o in ofertas]:
        ativos = [o for o in ofertas if o.ativo] or ofertas
        ranking = comparar_bancos(c, modelo, ix, ativos, True, perfil, falhas=[])
        melhor = next((r for r in ranking if r["tipo"] == "Banco"), None)
        st.session_state["banco_analise"] = melhor["opcao"] if melhor else ativos[0].nome
    oferta = next(o for o in ofertas if o.nome == st.session_state["banco_analise"])
    b = oferta.banco(modelo)
    avaliacao = perfil.avaliacao_usada(c)
    st.session_state["resultado"] = {
        "contrato": c, "modelo": modelo, "banco": b, "oferta": oferta, "indices": ix, "origem": origem,
        "perfil": perfil, "cenarios": comparar(c, b, ix, avaliacao), "limites": limites,
        "estudo": estudar_momentos(c, b, ix, limites, avaliacao), "assinatura": assinatura_dados(c, modelo, ix),
    }


def recalcular(r, modelo=None):
    """Refaz o cálculo com o banco e o perfil atuais; devolve o resultado novo ou None se falhar."""
    try:
        with st.spinner("Calculando…"):
            calcular(r["contrato"], modelo or r["modelo"], r["indices"], r["origem"], r["limites"])
        return st.session_state["resultado"]
    except (ValueError, ArithmeticError, TypeError, InvalidOperation) as exc:
        st.error(f"Não foi possível calcular: {exc}")
        return None


def aplicar_configuracao(c, modelo, ix, fonte=None, bancos=None, banco_analise=None, perfil=None, seguros=None):
    # Os editores recebem uma base estável. Suas alterações não são reaplicadas
    # sobre uma tabela já alterada a cada rerun do Streamlit.
    for chave in list(st.session_state):
        if chave.startswith("ed_"):
            del st.session_state[chave]
    extras = [{"Mês": e.mes_pre, "Valor (R$)": float(e.valor), "Descrição": e.descricao}
              for e in c.extras if e.tipo != "chaves"]
    custos = [{"Vencimento": d.data, "Valor (R$)": float(d.valor), "Descrição": d.descricao}
              for d in c.despesas_programadas]
    entrada_itens = [{"Valor (R$)": float(v)} for v in c.valores_entrada]
    resto = c.total_pre - sum((e.valor for e in c.extras), ZERO)
    tabela = bancos or linhas_bancos(ofertas_pesquisadas())
    seguros = seguros_pesquisados() if seguros is None else seguros
    perfil = perfil or Perfil(desconto_anual_pct=efetiva_de_nominal(ix.ipca_mensal * 1200).quantize(Decimal("0.01")))
    st.session_state.update({
        "valor_imovel": float(c.valor_imovel), "entrada": float(c.entrada),
        "primeira": c.primeira_parcela,
        "forma_entrada": "Parcelada" if c.parcelas_entrada else "À vista",
        "n_entrada": max(1, c.parcelas_entrada), "meses_pre": c.meses_pre,
        "mensal_pre": float(dinheiro(resto / c.meses_pre)) if c.meses_pre else 0.0,
        "valor_adicional": float(c.valor_chaves), "data_entrega": c.chaves,
        "juros_construtora": float(c.juros_simples_pos_mensal * 100),
        "incc": float(ix.incc_mensal * 100), "ipca": float(ix.ipca_mensal * 100), "tr": float(ix.tr_mensal * 100),
        "janela_medias": janela_das_medias(ix.incc_mensal * 100, ix.ipca_mensal * 100, ix.tr_mensal * 100),
        "apos_parcela": modelo.apos_parcela, "seguro_fixo": float(modelo.seguro_fixo),
        "seguro_modo": next(k for k, v in MODOS_SEGURO.items() if v == modelo.seguro_modo),
        "seguro_construtora": float(c.seguro_mensal_construtora),
        "despesas_construtora": float(c.despesas_extras_pos),
        "entrada_individual": bool(c.valores_entrada),
        "assinatura_manual": mes(c.assinatura) != somar_meses(mes(c.primeira_parcela), -1),
        "assinatura": c.assinatura,
        "habite_manual": c.data_habite_se is not None and mes(c.data_habite_se) != mes(c.primeira_pos),
        "habite_se": c.data_habite_se or mes(c.primeira_pos),
        "entrada_compra_diferente": modelo.entrada_compra != c.entrada,
        "entrada_banco": float(modelo.entrada_compra),
        "historico_importado": ix.historico,
        "fonte_indices": fonte or ("Histórico salvo + projeções" if ix.historico else "Só médias projetadas"),
        "bancos_base": tabela, "bancos_atual": tabela, "seguros_base": seguros, "seguros_atual": seguros,
        "bancos_versao": st.session_state.get("bancos_versao", 0) + 1,
        "perfil_avaliacao": float(perfil.avaliacao), "perfil_renda": float(perfil.renda), "perfil_idade": perfil.idade,
        "perfil_cota": perfil.aplicar_cota, "perfil_desconto": float(perfil.desconto_anual_pct),
        "extras_base": extras, "extras_atual": extras,
        "custos_base": custos, "custos_atual": custos,
        "entrada_itens_base": entrada_itens, "entrada_itens_atual": entrada_itens,
        "contrato_base": c, "banco_base": modelo, "indices_base": ix,
        "inicio_estudo": 0, "limite_mensal": 0.0, "credito_minimo": 0.0,
        "config_versao": st.session_state.get("config_versao", 0) + 1,
    })
    for chave in ("resultado", "bc_cache", "entrega_automatica", "banco_analise", "series_multibancos"):
        st.session_state.pop(chave, None)
    if banco_analise:
        st.session_state["banco_analise"] = banco_analise


def carregar_exemplo():
    c, ix = contrato_exemplo(), indices_exemplo()
    # Janeiro permanece com a construtora; a primeira prestação bancária é fevereiro/2027.
    modelo = banco_estimado(c.valor_imovel, Banco().entrada_compra, apos=1)
    aplicar_configuracao(c, modelo, ix, FONTE_EMBUTIDA)
    calcular(c, modelo, ix, "Dados de Wallace · " + FONTE_EMBUTIDA)
    st.session_state.update(perfil="Wallace", tela=TELAS[1])


def novo_contrato():
    hoje = datetime.now(ZoneInfo("America/Sao_Paulo")).date()
    primeira = vencimento(date(hoje.year, hoje.month, 8), 1)
    c = Contrato(valor_imovel=ZERO, entrada=ZERO, parcelas_entrada=0,
        assinatura=mes(hoje), primeira_parcela=primeira, total_pre=ZERO,
        meses_pre=0, extras=(), inicio_correcao=mes(primeira),
        data_habite_se=mes(primeira), hipotese_quitacao="juros_decorridos", ordem_correcao="antes")
    aplicar_configuracao(c, banco_estimado(ZERO), indices_exemplo(), FONTE_EMBUTIDA)
    st.session_state.update(perfil="Meu contrato", tela=TELAS[0], valor_imovel=None)


def navegar(tela):
    if st.session_state.get("tela") == TELAS[0] and tela != TELAS[0]:
        consolidar_editores()
    if st.session_state.get("tela") == TELAS[1] and tela != TELAS[1]:
        consolidar_bancos()
    st.session_state["proxima_tela"] = tela
    st.rerun()


def consolidar_editores():
    for nome in ("extras", "custos", "entrada_itens"):
        st.session_state[nome + "_base"] = list(st.session_state.get(nome + "_atual", []))
    st.session_state["config_versao"] += 1


def ao_navegar():
    if st.session_state.get("tela_anterior") == TELAS[0]:
        consolidar_editores()
    if st.session_state.get("tela_anterior") == TELAS[1]:
        consolidar_bancos()


def adicionar_reforco(tipo):
    consolidar_editores()
    itens = list(st.session_state["extras_base"])
    intervalo = 6 if tipo == "Semestral" else 12
    existentes = [int(x["Mês"]) for x in itens if str(x.get("Descrição", "")).startswith(tipo) and pd.notna(x["Mês"])]
    n = st.session_state.get("meses_pre", 0)
    itens.append({"Mês": min(n, max(existentes, default=0) + intervalo) or 1,
                  "Valor (R$)": 0.0, "Descrição": tipo + f" {len(existentes)+1}"})
    st.session_state["extras_base"] = itens
    st.session_state["extras_atual"] = itens


def editor_tabela(nome, colunas, configs=None):
    df = pd.DataFrame(st.session_state.get(nome + "_base", []), columns=colunas)
    tipos = {k: "float64" for k in colunas if k in ("Mês", "Valor (R$)")}
    if tipos:
        df = df.astype(tipos)
    editado = st.data_editor(df, num_rows="dynamic", hide_index=True, width="stretch",
        key=f"ed_{nome}_{st.session_state['config_versao']}", column_config=configs or {})
    st.session_state[nome + "_atual"] = editado.to_dict("records")
    return editado


def abrir_arquivo_salvo():
    try:
        arquivo = st.session_state["config_upload"]
        dados = json.loads(arquivo.getvalue())
        c, b, ix = carregar_configuracao(arquivo.getvalue())
        raw = dados.get("restricoes_estudo", {})
        limites = RestricoesEstudo(raw.get("primeira_parcela", 0),
            decimal(raw.get("limite_mensal_construtora", 0)), decimal(raw.get("financiamento_minimo", 0)))
        limites.validar(c)
        tabela = bancos_salvos(dados.get("bancos"))
        # Só arquivos 7.0 trazem seguros por banco; nos anteriores vale a estimativa geral, como antes.
        seguros = [r for r in dados.get("seguros_bancos", []) if isinstance(r, dict)]
        if not tabela:
            # Arquivo anterior à tabela de bancos: parte das linhas pesquisadas e
            # reescreve a do banco salvo com as condições que estavam no arquivo.
            tabela = linhas_bancos(ofertas_pesquisadas(b.prazo_meses, b.despesas_financiadas))
        if b.instituicao not in [t["Banco / linha"] for t in tabela]:
            tabela.insert(0, {})
        for linha in tabela:
            if not linha or linha.get("Banco / linha") == b.instituicao:
                linha.update({"Comparar": True, "Banco / linha": b.instituicao, "Indexador": b.indexador,
                    "Taxa (% a.a.)": float(b.nominal_anual_pct), "Tipo da taxa": "Nominal", "Sistema": b.sistema,
                    "Prazo (meses)": b.prazo_meses, "Cota máx. (%)": float(b.cota_pct or linha.get("Cota máx. (%)") or 0),
                    "Tarifa mensal (R$)": float(b.tarifa_mensal), "Despesas financiadas (R$)": float(b.despesas_financiadas)})
                break
        pf = dados.get("perfil") or {}
        if pf:
            perfil = Perfil(dinheiro(pf.get("avaliacao", 0)), dinheiro(pf.get("renda", 0)), int(pf.get("idade", 0)),
                            bool(pf.get("aplicar_cota", True)), decimal(pf.get("desconto_anual_pct", 0)))
        else:  # arquivos antigos não tinham cota nem valor presente
            perfil = Perfil(aplicar_cota=False, desconto_anual_pct=efetiva_de_nominal(ix.ipca_mensal * 1200).quantize(Decimal("0.01")))
        perfil.validar()
        # Executado antes de desenhar os controles: só aplica o arquivo inteiro
        # depois de validá-lo, sem sobrescrever widgets já exibidos no rerun.
        aplicar_configuracao(c, b, ix, bancos=tabela, banco_analise=dados.get("banco_analise") or b.instituicao,
                             perfil=perfil, seguros=seguros)
        calcular(c, b, ix, dados.get("origem_indices", "Arquivo salvo"), limites)
        st.session_state.update(perfil="Simulação salva", tela=TELAS[1], inicio_estudo=limites.primeira_parcela,
            limite_mensal=float(limites.limite_mensal_construtora), credito_minimo=float(limites.financiamento_minimo))
        if dados.get("versao") not in ("7.0",):
            st.session_state["aviso_importacao"] = ("Arquivo de versão anterior: valores e datas preservados. "
                "O banco salvo virou uma linha da tabela de bancos; a cota de financiamento veio desligada para manter os totais.")
    except (ValueError, TypeError, UnicodeError, KeyError, AttributeError, InvalidOperation) as exc:
        st.session_state["erro_importacao"] = f"Não foi possível abrir o arquivo: {exc}"


def reabrir_configuracao():
    with st.expander("Abrir uma simulação salva (.json)"):
        st.caption("Reabra valores, datas e ajustes que você salvou neste aplicativo.")
        arquivo = st.file_uploader("Arquivo de parâmetros", type="json", key="config_upload")
        st.button("Abrir simulação", key="reabrir", disabled=arquivo is None, on_click=abrir_arquivo_salvo)


def indices_opcionais(ix, primeira, nentrada, npre, prazo):
    historico, origem = {}, "Médias projetadas"
    with st.expander("Índices dos meses já publicados — opcional"):
        st.caption(f"O aplicativo já traz INCC, IPCA e TR publicados pelo Banco Central até {HISTORICO_BCB_ULTIMO['IPCA']} "
                   f"(TR até {HISTORICO_BCB_ULTIMO['TR']}), sem consultar a internet. Meses passados usam esses valores; "
                   "o futuro e eventuais lacunas usam as médias projetadas.")
        opcoes = [FONTE_EMBUTIDA, "Só médias projetadas", "Banco Central + projeções", "CSV histórico + projeções"]
        if st.session_state.get("historico_importado"):
            opcoes.append("Histórico salvo + projeções")
        if st.session_state.get("fonte_indices") not in opcoes:
            st.session_state["fonte_indices"] = FONTE_EMBUTIDA
        fonte = st.radio("Fonte dos índices", opcoes, key="fonte_indices")
        if fonte == FONTE_EMBUTIDA:
            historico, origem = historico_embutido(), fonte
        elif fonte == "Histórico salvo + projeções":
            historico = st.session_state["historico_importado"]
            origem = fonte
        elif fonte == "CSV histórico + projeções":
            st.download_button("Modelo CSV de índices", b"mes;incc_pct;ipca_pct;tr_pct\n2025-03;;;\n", "modelo_indices.csv", key="modelo_indices")
            arquivo = st.file_uploader("Histórico de INCC, IPCA e TR, em %", type="csv", key="indices_upload")
            if arquivo:
                historico, origem = importar_indices(arquivo.getvalue()), "CSV histórico + projeções"
        elif fonte == "Banco Central + projeções":
            chave = (primeira, nentrada, npre, prazo)
            st.caption("Use só para atualizar meses publicados depois da versão incorporada. A consulta acontece apenas ao clicar.")
            if st.button("Buscar índices publicados", key="buscar_bc"):
                try:
                    st.session_state["bc_cache"] = (chave, baixar_indices_bcb(somar_meses(primeira, -13),
                        somar_meses(primeira, nentrada + npre + max(100, prazo) + 99)))
                except Exception as exc:
                    st.session_state.pop("bc_cache", None)
                    st.error(f"Consulta não concluída: {exc}")
            cache = st.session_state.get("bc_cache")
            if cache and cache[0] == chave:
                historico, origem = mesclar_historicos(historico_embutido(), cache[1]), fonte
                st.caption(f"{len(historico)} meses consultados. Lacunas e meses futuros usam as médias.")
            else:
                st.caption("Clique em Buscar para aplicar o histórico. Até lá, valem as médias projetadas.")
    return replace(ix, historico=historico), origem


def sincronizar_janela():
    """Mantém a escolha de médias coerente com os percentuais em uso."""
    atual = st.session_state.get("janela_medias")
    valores = tuple(st.session_state.get(k) for k in ("incc", "ipca", "tr"))
    if atual == "Personalizado" or any(v is None for v in valores):
        return
    st.session_state["janela_medias"] = janela_das_medias(*valores)


def aplicar_janela():
    medias = medias_da_janela(st.session_state.get("janela_medias"))
    if medias:
        st.session_state.update(incc=float(medias["INCC"]), ipca=float(medias["IPCA"]), tr=float(medias["TR"]))


def tabela_medias():
    def anual(mensal):
        return pct_br(((1 + Decimal(mensal) / 100) ** 12 - 1) * 100, 2)
    linhas = []
    for janela, medias in MEDIAS_BCB.items():
        rotulo = "10 anos" if janela == 120 else f"{janela} meses"
        linhas.append({"Janela": rotulo + (" · recomendada" if janela == 36 else ""),
            **{f"{nome} (% a.m.)": pct_br(medias[nome], 4) for nome in ("INCC", "IPCA", "TR")},
            **{f"{nome} (% a.a.)": anual(medias[nome]) for nome in ("INCC", "IPCA", "TR")}})
    linhas.append({"Janela": "Padrão da versão 5.1", "INCC (% a.m.)": pct_br(MEDIAS_V51["INCC"], 4),
        "IPCA (% a.m.)": pct_br(MEDIAS_V51["IPCA"], 4), "TR (% a.m.)": "—",
        "INCC (% a.a.)": anual(MEDIAS_V51["INCC"]), "IPCA (% a.a.)": anual(MEDIAS_V51["IPCA"]), "TR (% a.a.)": "—"})
    return pd.DataFrame(linhas)


def editar_dados():
    base, banco_base, ix_base = (st.session_state[k] for k in ("contrato_base", "banco_base", "indices_base"))
    st.subheader("Preencha os valores do seu contrato")
    st.write("Aqui entram o contrato com a construtora e as médias de inflação. As taxas dos bancos ficam na tela Comparar bancos.")
    with st.container(border=True):
        st.markdown("**Imóvel e entrada**")
        a, b = st.columns(2)
        with a:
            valor = moeda_input("Preço original do imóvel (R$)", "valor_imovel", None)
            entrada = moeda_input("Entrada total (R$)", "entrada")
            primeira = data_input("Primeiro vencimento à construtora", "primeira", base.primeira_parcela)
        with b:
            forma = st.selectbox("Como você paga a entrada?", ["À vista", "Parcelada"], key="forma_entrada")
            nentrada = int(inteiro("Quantidade de parcelas da entrada", "n_entrada", 1, 1, 120)) if forma == "Parcelada" else 0
            st.caption("O calendário considera a entrada parcelada primeiro e, depois, as mensais da obra. A entrada à vista ocorre na assinatura.")

    with st.container(border=True):
        st.markdown("**Mensais da obra, semestrais, anuais e chaves**")
        a, b = st.columns(2)
        with a:
            npre = int(inteiro("Quantidade de mensais da obra (após a entrada)", "meses_pre", 0, 0, 240))
            mensal = moeda_input("Valor original de cada mensal da obra (R$)", "mensal_pre")
        with b:
            adicional = moeda_input("Valor original da parcela de chaves (R$)", "valor_adicional")
            if adicional and base.valor_chaves == 0:
                anterior = st.session_state.get("entrega_automatica", base.chaves)
                if st.session_state.get("data_entrega") == anterior:
                    inicio_final = vencimento(primeira, nentrada + npre)
                    sugestao = date(inicio_final.year, inicio_final.month, min(30, monthrange(inicio_final.year, inicio_final.month)[1]))
                    st.session_state["data_entrega"] = sugestao
                    st.session_state["entrega_automatica"] = sugestao
            entrega = data_input("Vencimento da parcela de chaves", "data_entrega", base.chaves) if adicional else None
        st.markdown("**Reforços além das mensais**")
        st.caption("Informe cada semestral ou anual abaixo. Mês 1 é a primeira mensal da obra, depois da entrada. Os valores serão somados automaticamente; não inclua a parcela de chaves nesta tabela.")
        a, b = st.columns(2)
        a.button("Adicionar semestral", key="adicionar_semestral", on_click=adicionar_reforco, args=("Semestral",), disabled=npre == 0)
        b.button("Adicionar anual", key="adicionar_anual", on_click=adicionar_reforco, args=("Anual",), disabled=npre == 0)
        ed = editor_tabela("extras", ["Mês", "Valor (R$)", "Descrição"], {
            "Mês": st.column_config.NumberColumn("Mês da fase de obra", min_value=1, step=1),
            "Valor (R$)": st.column_config.NumberColumn(min_value=0.0, format="%.2f")})
        extras = []
        for _, r in ed.iterrows():
            if pd.isna(r["Mês"]) or pd.isna(r["Valor (R$)"]) or float(r["Mês"]) != int(r["Mês"]):
                raise ValueError("Complete o mês e o valor de cada reforço, ou remova a linha vazia.")
            descricao = str(r["Descrição"]) if pd.notna(r["Descrição"]) else "Reforço"
            extras.append(Extra(int(r["Mês"]), dinheiro(r["Valor (R$)"]), descricao,
                "semestral" if descricao.lower().startswith("semestral") else "extra"))
        if adicional:
            extras.append(Extra(npre, dinheiro(adicional), "Chaves", "chaves"))
        # A soma original importada pode conter centavos de ajuste na última
        # mensal. É preservada enquanto a mensal e a quantidade não mudarem.
        original_mensal = dinheiro((base.total_pre - sum((e.valor for e in base.extras), ZERO)) / base.meses_pre) if base.meses_pre else ZERO
        mensais_total = (base.total_pre - sum((e.valor for e in base.extras), ZERO)
            if npre == base.meses_pre and dinheiro(mensal) == original_mensal else dinheiro(mensal) * npre)
        total_pre = mensais_total + sum((e.valor for e in extras), ZERO)
        st.caption(f"Mensais: {reais(mensais_total)} · Reforços e chaves: {reais(total_pre - mensais_total)} · Total original da fase: {reais(total_pre)}.")

    with st.container(border=True):
        st.markdown("**Juros da construtora e projeção dos índices**")
        sincronizar_janela()
        st.radio("Médias usadas para projetar INCC, IPCA e TR", list(JANELAS_MEDIAS), key="janela_medias",
                 horizontal=True, on_change=aplicar_janela,
                 help="Médias geométricas mensais do Banco Central, já calculadas e incorporadas ao aplicativo.")
        st.write(f"Construtora: **{st.session_state['juros_construtora']:.2f}% de juros simples por mês · 100 parcelas**. "
                 f"Projeções mensais: **INCC {st.session_state['incc']:.4f}% · IPCA {st.session_state['ipca']:.4f}% · TR {st.session_state['tr']:.4f}%**.")
        st.caption("Meses já publicados usam os índices reais; os futuros usam as médias escolhidas. O INCC e o IPCA corrigem a construtora; "
                   "a TR ou o IPCA corrigem o saldo no banco, conforme a linha de cada um.")
        with st.expander("Ajustar juros e médias projetadas"):
            a, b = st.columns(2)
            with a:
                juros = percentual("Juros simples da construtora (% ao mês)", "juros_construtora", 1)
                incc = percentual("INCC projetado (% ao mês)", "incc", .5192, -99.0)
            with b:
                ipca = percentual("IPCA projetado (% ao mês)", "ipca", .3848, -99.0)
                tr = percentual("TR projetada (% ao mês)", "tr", .1306, -99.0)
            st.caption("As médias são aplicadas aos meses sem índice publicado. Ao digitar outros valores, a escolha acima passa a Personalizado. Preencha zero para simular sem correção.")
        with st.expander("Como as médias foram calculadas e o que elas representam"):
            st.caption(f"Médias geométricas mensais dos últimos meses publicados de cada série do Banco Central (INCC-DI 192, IPCA 433, TR 226), "
                       f"até {HISTORICO_BCB_ULTIMO['IPCA']} para INCC e IPCA e até {HISTORICO_BCB_ULTIMO['TR']} para a TR. Consulta em {HISTORICO_BCB_CONSULTA}.")
            st.dataframe(tabela_medias(), hide_index=True, width="stretch")
            st.markdown(AVALIACAO_MEDIAS)

    individuais, custos = (), []
    with st.expander("Ajustar seguros e despesas — opcional"):
        a, b = st.columns(2)
        with a:
            modos = list(MODOS_SEGURO) if banco_base.seguro_modo == "perfil_pdf" else list(MODOS_SEGURO)[:2]
            modo = st.selectbox("Seguro dos bancos (MIP + DFI)", modos, key="seguro_modo",
                help="O mesmo modelo vale para todos os bancos da comparação.")
            fixo = moeda_input("Seguro mensal informado (R$)", "seguro_fixo") if MODOS_SEGURO[modo] == "fixo" else st.session_state["seguro_fixo"]
            seguro_c = moeda_input("Seguro mensal da construtora (R$)", "seguro_construtora")
        with b:
            despesas_c = moeda_input("Outra despesa à vista da construtora (R$)", "despesas_construtora")
            st.caption("Tarifa mensal e despesas financiadas de cada banco ficam na tabela de Comparar bancos.")
        st.caption("No automático, o seguro usa as proporções de uma proposta real de referência: uma parte acompanha o valor do imóvel (DFI) e outra o saldo (MIP). "
                   "É uma aproximação igual para todos os bancos; o MIP verdadeiro cresce com a idade e muda de banco para banco. Com uma proposta em mãos, informe o valor mensal.")
        st.markdown("**Registro e outras despesas com vencimento próprio**")
        ed = editor_tabela("custos", ["Vencimento", "Valor (R$)", "Descrição"], {
            "Vencimento": st.column_config.DateColumn(format="DD/MM/YYYY"),
            "Valor (R$)": st.column_config.NumberColumn(min_value=0.0, format="%.2f")})
        for _, r in ed.iterrows():
            if pd.isna(r["Vencimento"]) or pd.isna(r["Valor (R$)"]):
                raise ValueError("Complete data e valor das despesas, ou remova a linha vazia.")
            dia = r["Vencimento"].date() if isinstance(r["Vencimento"], pd.Timestamp) else r["Vencimento"]
            custos.append(DespesaProgramada(dia, dinheiro(r["Valor (R$)"]), str(r["Descrição"])))
        st.caption("Essas despesas continuam nas datas indicadas, inclusive após o repasse. Confira se já estão dentro das despesas financiadas para evitar contagem em duplicidade.")

    primeira_pos = vencimento(primeira, nentrada + npre)
    with st.expander("Ajustar datas e detalhar a entrada — opcional"):
        st.checkbox("Informar um mês de assinatura diferente do mês anterior à primeira parcela", key="assinatura_manual")
        assinatura = data_input("Mês da assinatura", "assinatura", base.assinatura) if st.session_state["assinatura_manual"] else somar_meses(mes(primeira), -1)
        st.checkbox("Informar um habite-se diferente do início das 100 parcelas", key="habite_manual")
        habite = data_input("Mês do habite-se / início dos juros", "habite_se", mes(primeira_pos)) if st.session_state["habite_manual"] else (mes(primeira_pos) if base.data_habite_se is not None else None)
        if nentrada and st.checkbox("Detalhar valores diferentes para cada parcela da entrada", key="entrada_individual"):
            ed = editor_tabela("entrada_itens", ["Valor (R$)"], {
                "Valor (R$)": st.column_config.NumberColumn(min_value=0.0, format="%.2f")})
            if ed["Valor (R$)"].isna().any():
                raise ValueError("Complete os valores individuais da entrada.")
            individuais = tuple(dinheiro(v) for v in ed["Valor (R$)"])
            st.caption("A quantidade e a soma devem fechar com a entrada informada. Desmarque para dividir igualmente.")
        distinta = st.checkbox("Usar outra entrada no exercício de financiamento bancário desde a compra", key="entrada_compra_diferente")
        compra = moeda_input("Entrada no exercício desde a compra (R$)", "entrada_banco") if distinta else entrada

    if valor is None or valor <= 0:
        raise ValueError("Informe o preço do imóvel para calcular a comparação.")
    if any(v is None for v in (entrada, mensal, adicional, juros, incc, ipca, tr, seguro_c, despesas_c, fixo, compra)):
        raise ValueError("Complete os campos vazios; use zero quando não houver pagamento.")
    if npre == 0 and mensal:
        raise ValueError("Sem mensais da obra, deixe o valor dessas mensais em zero.")
    c = replace(base, valor_imovel=dinheiro(valor), entrada=dinheiro(entrada), parcelas_entrada=nentrada,
        assinatura=mes(assinatura), primeira_parcela=primeira, total_pre=total_pre, meses_pre=npre,
        meses_pos=PRAZO_CONSTRUTORA, extras=tuple(extras), juros_simples_pos_mensal=decimal(juros)/100,
        inicio_correcao=base.inicio_correcao if primeira == base.primeira_parcela else mes(primeira),
        despesas_extras_pos=dinheiro(despesas_c), data_chaves=entrega, data_habite_se=mes(habite) if habite else None,
        valores_entrada=individuais, despesas_programadas=tuple(custos), seguro_mensal_construtora=dinheiro(seguro_c))
    padrao = banco_estimado(valor)
    b = replace(banco_base, apos_parcela=st.session_state["apos_parcela"],
        seguro_modo=MODOS_SEGURO[modo], seguro_fixo=dinheiro(fixo),
        dfi_estimado=padrao.dfi_estimado if MODOS_SEGURO[modo] == "estimado" else banco_base.dfi_estimado,
        entrada_compra=dinheiro(compra))
    ix = replace(ix_base, incc_mensal=decimal(incc)/100, ipca_mensal=decimal(ipca)/100, tr_mensal=decimal(tr)/100)
    ix, origem = indices_opcionais(ix, primeira, nentrada, npre, 420)
    return c, b, ix, origem


def tela_dados():
    erro, dados = None, None
    try:
        dados = editar_dados()
        c, b, ix, _ = dados
        validar_comparador(c); b.validar(); ix.validar()
        st.info(f"Calendário das 100 parcelas: {c.primeira_pos:%m/%Y} a {c.fim:%m/%Y}. "
                f"Saldo original dessa fase: {reais(c.saldo_base_pos)}; as correções entram na projeção.")
        if c.valor_chaves:
            st.caption(f"Chaves: valor original de {reais(c.valor_chaves)}, em {c.chaves:%d/%m/%Y}. Se ainda estiverem em aberto no repasse, serão incluídas no saldo com a correção acumulada.")
        atual = st.session_state.get("resultado")
        if atual and atual["assinatura"] != assinatura_dados(c, b, ix):
            st.session_state.pop("resultado", None)
    except (ValueError, ArithmeticError, TypeError, InvalidOperation) as exc:
        erro = str(exc)
        st.session_state.pop("resultado", None)
    if st.button("Calcular e comparar os bancos", type="primary", key="calcular", width="stretch"):
        if erro:
            st.error(erro)
        else:
            try:
                with st.spinner("Calculando a construtora e os bancos…"):
                    calcular(*dados)
                navegar(TELAS[1])
            except (ValueError, ArithmeticError, TypeError, InvalidOperation) as exc:
                st.error(str(exc))
    elif erro:
        st.info(erro)
    else:
        st.caption("Depois de alterar os dados, clique em Calcular. A tela seguinte compara a construtora com todos os bancos.")
    reabrir_configuracao()


def tabela_valores(linhas):
    return pd.DataFrame([{k: reais(v) if isinstance(v, Decimal) else v for k, v in r.items()} for r in linhas])


def notas_resultado(r):
    c, ix = r["contrato"], r["indices"]
    st.caption(f"Estimativa, não proposta. Meses projetados: INCC {ix.incc_mensal*100:.4f}%, IPCA {ix.ipca_mensal*100:.4f}% e TR {ix.tr_mensal*100:.4f}% ao mês. "
               f"Índices: {r['origem']}. O passado também é simulado. As taxas dos bancos são mínimas divulgadas; "
               "a proposta de cada pessoa, o seguro pela idade e o custo efetivo total (CET) podem mudar o resultado.")
    if not c.seguro_mensal_construtora:
        st.caption("Seguro da construtora não informado: não incluído. ITBI, escritura e registro do financiamento não entram, salvo se você os lançou como despesa.")


def arquivos_resultado(r):
    assinatura = (b"7.0:" + assinatura_dados(r["contrato"], r["banco"], r["indices"])
                  + json.dumps([asdict(r["limites"]), asdict(r["perfil"])], default=str).encode())
    if r.get("xlsx_assinatura") != assinatura:
        r["xlsx"] = exportar_xlsx(r["contrato"], r["banco"], r["indices"], r["cenarios"],
            r["estudo"], r["limites"], r["origem"])
        r["xlsx_assinatura"] = assinatura
    a, b = st.columns(2)
    a.download_button(f"Baixar Excel de {r['banco'].instituicao} (.xlsx)", r["xlsx"], "comparacao_financiamento.xlsx",
        "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet", key="baixar_excel", width="stretch")
    b.download_button("Salvar minha simulação (.json)", parametros_json(r["contrato"], r["banco"], r["indices"], r["origem"], r["limites"],
            limpar_registros(st.session_state.get("bancos_atual")), r["banco"].instituicao, r["perfil"],
            limpar_registros(st.session_state.get("seguros_atual"))),
        "parametros.json", "application/json", key="salvar_parametros", width="stretch")
    st.caption("Excel: construtora × o banco em análise, com resumo, composição mensal, cronogramas, parâmetros e estudo de transferência. "
               "JSON: reabre contrato, tabela de bancos e perfil no aplicativo.")


def cartao_cenario(titulo, cs, corte, detalhe):
    futuro = valores_mensais(cs, corte)
    with st.container(border=True):
        st.markdown(f"**{titulo}**")
        st.caption(detalhe)
        st.metric("Soma total da compra", reais(cs.total))
        st.write(f"Último desembolso: **{cs.linhas[-1].data:%m/%Y}**")
        st.write(f"Maior mês após o repasse: **{reais(max((x['Pagamento'] for x in futuro), default=ZERO))}**")
        parcelas = [l for l in cs.linhas if eh_banco(l)]
        if parcelas:
            st.write(f"Primeira prestação do banco: **{reais(parcelas[0].pagamento)}**")
        if cs.complemento_a_vista:
            st.write(f"À vista no repasse (fora da cota): **{reais(cs.complemento_a_vista)}**")


def campo_corte(r, rotulo="Parcelas finais pagas à construtora antes do repasse"):
    """Mesmo corte em todas as telas; recalcula quando muda."""
    modelo = r["modelo"]
    apos = inteiro(rotulo, "apos_parcela", modelo.apos_parcela, 0, 99,
        "Zero transfere antes da primeira das 100 parcelas. A tela Quando transferir testa todos os meses.")
    if apos is not None and int(apos) != modelo.apos_parcela:
        return recalcular(r, replace(modelo, apos_parcela=int(apos))) or r
    return r


def escolher_banco(r):
    """Seletor do banco em análise. Recalcula se o banco, sua linha na tabela ou o perfil mudaram."""
    ofertas, _ = ofertas_atuais()
    if not ofertas:
        st.warning("Não há banco válido na tabela. Volte a Comparar bancos e inclua ao menos um.")
        return None
    nomes = [o.nome for o in ofertas if o.ativo] + [o.nome for o in ofertas if not o.ativo]
    if st.session_state.get("banco_analise") not in nomes:
        st.session_state["banco_analise"] = nomes[0]
    a, d = st.columns([1, 1.6])
    nome = a.selectbox("Banco em análise", nomes, key="banco_analise",
        help="Qualquer linha da tabela de Comparar bancos. Para mudar taxa, sistema ou prazo, edite a tabela.")
    oferta = next(o for o in ofertas if o.nome == nome)
    d.markdown(f'<div class="faixa uma"><div class="item"><div class="rotulo">{html.escape(oferta.referencia)}</div>'
               f'<div class="valor menor">{html.escape(oferta.resumo)}</div></div></div>', unsafe_allow_html=True)
    if asdict(oferta.banco(r["modelo"])) != asdict(r["banco"]) or perfil_atual() != r["perfil"]:
        return recalcular(r)
    return r


def tela_detalhe(r):
    st.subheader("Construtora × um banco, em detalhe")
    r = escolher_banco(r)
    if r is None:
        return
    r = campo_corte(r, "Quantas parcelas finais você paga à construtora antes do repasse?")
    c, b, ix = (r[k] for k in ("contrato", "banco", "indices"))
    nome = b.instituicao
    cenarios = r["cenarios"]
    corte = estado_da_divida(c, ix, b.apos_parcela).data
    modo = st.radio("Qual comparação você quer ver?", ["Mesmo término da construtora", "Prazo da linha na tabela de bancos"],
        horizontal=True, key="modo_comparacao")
    chave = "banco_referencia" if modo.startswith("Mesmo") else "banco_escolhido"
    banco, construtora = cenarios[chave], cenarios["construtora"]
    st.info(f"As duas opções terminam em {c.fim:%m/%Y}. Após o repasse, {nome} usa as {100-b.apos_parcela} mensais restantes." if chave == "banco_referencia"
        else f"{nome} usa os {b.prazo_meses} meses da tabela de bancos; a construtora mantém suas 100 parcelas. Prazo maior alivia o mês e aumenta a soma.")
    st.caption(f"Primeira prestação bancária em {vencimento(c.primeira_pos, b.apos_parcela):%m/%Y}. Os pagamentos anteriores ao repasse entram na soma dos dois caminhos.")
    a, d = st.columns(2)
    with a:
        cartao_cenario("Continuar na construtora", construtora, corte, "100 parcelas pós-chaves, com juros simples e correção")
    with d:
        cartao_cenario(f"Transferir o saldo para {nome}", banco, corte,
                       f"{banco.parcelas_banco} prestações · {b.sistema} · {b.indexador} + {pct_br(b.nominal_anual_pct, 4)} a.a. nominal")
    diferenca = banco.total - construtora.total
    if diferenca:
        vencedor = "Construtora" if diferenca > 0 else nome
        st.success(f"{vencedor}: menor soma neste cenário, por {reais(abs(diferenca))}.")
    else:
        st.info("As duas opções têm a mesma soma total neste cenário.")
    desconto = r["perfil"].desconto_mensal
    linhas = []
    for rotulo, cs in [("Construtora", construtora), (nome, banco)]:
        antes = sum((l.pagamento for l in cs.linhas if l.data <= corte), ZERO)
        linhas.append({"Plano": rotulo, "Até o corte": antes, "Depois do corte": cs.total-antes,
            "Total da compra": cs.total, "Acima do preço original": cs.total-c.valor_imovel,
            "Valor presente no corte": valor_presente(cs, corte, desconto)})
    st.dataframe(tabela_valores(linhas), hide_index=True, width="stretch")
    st.caption(f"O banco quitar a construtora não cria um segundo pagamento do mesmo principal. O valor presente traz os pagamentos futuros "
               f"à data do corte a {pct_br(r['perfil'].desconto_anual_pct)} ao ano (ajuste em Comparar bancos).")
    a, d = st.columns(2)
    if a.button("Ver as parcelas futuras", key="ir_parcelas", type="primary", width="stretch"):
        navegar(TELAS[3])
    if d.button("Encontrar o melhor mês para transferir", key="ir_estudo", width="stretch"):
        navegar(TELAS[4])
    arquivos_resultado(r)
    notas_resultado(r)
    with st.expander(f"Como o saldo para {nome} foi calculado?"):
        e = estado_da_divida(c, ix, b.apos_parcela)
        st.dataframe(tabela_valores([
            {"Componente": "Principal ainda não amortizado", "Valor": e.base},
            {"Componente": "Correção acumulada ainda devida", "Valor": e.correcao},
            {"Componente": "Juros já decorridos, conforme hipótese de quitação", "Valor": e.juros_decorridos},
            {"Componente": "Saldo estimado para quitar a construtora", "Valor": e.saldo},
            {"Componente": "Despesas financiadas no banco", "Valor": b.despesas_financiadas},
            {"Componente": "Pago à vista no repasse, por causa da cota do banco", "Valor": -banco.complemento_a_vista},
            {"Componente": f"Crédito estimado em {nome}", "Valor": banco.saldo_financiado},
        ]), hide_index=True, width="stretch")
        st.caption("Inclui a correção já distribuída nas parcelas ainda abertas, inclusive chaves, quando devidas. O valor final de quitação deve ser conferido com a construtora.")
    with st.expander(f"Exercício adicional: {nome} desde a compra"):
        st.caption(f"Entrada à vista de {reais(b.entrada_compra)} e crédito integral no início. É um exercício; não reproduz liberações durante a obra nem a cota do banco. Ajuste a entrada em Meu contrato, se necessário.")
        st.dataframe(pd.DataFrame([{"Plano": cenarios[k].nome, "Total da compra": reais(cenarios[k].total),
            "Meses no banco": cenarios[k].parcelas_banco} for k in ("construtora", "banco_compra_referencia", "banco_compra")]), hide_index=True, width="stretch")
    explicacao_modelo(r)


def grafico_mensal(df, colunas):
    dados = df[["Mês"] + colunas].melt(id_vars="Mês", var_name="Plano", value_name="Pagamento")
    chart = alt.Chart(dados).mark_line(strokeWidth=2.5).encode(
        x=alt.X("Mês:T", title=None), y=alt.Y("Pagamento:Q", title="Desembolso no mês (R$)"),
        color=alt.Color("Plano:N", scale=alt.Scale(range=["#6654B0", "#248C89"]), legend=alt.Legend(orient="bottom")),
        tooltip=[alt.Tooltip("Mês:T", format="%m/%Y"), "Plano:N", alt.Tooltip("Pagamento:Q", format=",.2f")])
    st.altair_chart(chart.properties(height=300), width="stretch")


def tela_parcelas(r):
    st.subheader("Planeje os pagamentos de cada mês")
    r = escolher_banco(r)
    if r is None:
        return
    c, b, ix = (r[k] for k in ("contrato", "banco", "indices"))
    nome = b.instituicao
    modo = st.radio(f"Prazo de {nome} neste planejamento", ["Prazo da tabela de bancos", "Mesmo término da construtora"], horizontal=True, key="modo_parcelas")
    chave = "banco_escolhido" if modo.startswith("Prazo") else "banco_referencia"
    col_banco = "Banco prazo escolhido (R$)" if chave == "banco_escolhido" else "Banco mesmo término (R$)"
    inicio = st.radio("Período que quero ver", ["A partir do repasse", "Todo o contrato"], horizontal=True, key="periodo_parcelas")
    corte = estado_da_divida(c, ix, b.apos_parcela).data
    plano = plano_mensal(r["cenarios"], corte if inicio == "A partir do repasse" else None)
    df = pd.DataFrame([{**x, **{k: float(v) for k, v in x.items() if isinstance(v, Decimal)}} for x in plano])
    df["Mês"] = pd.to_datetime(df["Mês"])
    rotulo_banco = f"{nome} (R$)"
    df = df[["Mês", "Construtora (R$)", col_banco, "Período"]].rename(columns={col_banco: rotulo_banco})
    fim = max(mes(r["cenarios"][k].linhas[-1].data) for k in ("construtora", chave))
    df = df[df["Mês"] <= pd.Timestamp(fim)]
    st.caption(f"{nome} em {r['cenarios'][chave].parcelas_banco} meses, pelo sistema {b.sistema}. As mensais, reforços, chaves e despesas separadas são somados no mês do vencimento. Valores após a quitação aparecem como zero.")
    a, d = st.columns(2)
    for container, rotulo, k in ((a, "Construtora", "construtora"), (d, nome, chave)):
        mensais = valores_mensais(r["cenarios"][k], corte)
        with container:
            st.markdown(f"**{rotulo} após o repasse**")
            st.write(f"Primeiro mês: **{reais(mensais[0]['Pagamento'])}** · Maior mês: **{reais(max(x['Pagamento'] for x in mensais))}** · Último mês: **{reais(mensais[-1]['Pagamento'])}**")
    grafico_mensal(df, ["Construtora (R$)", rotulo_banco])
    anos = ["Todos"] + [str(a) for a in sorted(df["Mês"].dt.year.unique())]
    if st.session_state.get("ano_parcelas") not in anos:
        st.session_state["ano_parcelas"] = "Todos"
    ano = st.selectbox("Filtrar os pagamentos por ano", anos, key="ano_parcelas")
    st.markdown("**Composição de cada parcela**")
    detalhar = st.radio("De qual plano você quer ver a composição?", ["Construtora", "Banco em análise"],
        horizontal=True, key="plano_composicao")
    chave_detalhe = "construtora" if detalhar == "Construtora" else chave
    composicao = composicao_parcelas(r["cenarios"][chave_detalhe], corte if inicio == "A partir do repasse" else None)
    parcelas = pd.DataFrame([{k: float(v) if isinstance(v, Decimal) else v for k, v in linha.items()} for linha in composicao])
    parcelas["Vencimento"] = pd.to_datetime(parcelas["Vencimento"])
    if ano != "Todos":
        parcelas = parcelas[parcelas["Vencimento"].dt.year == int(ano)]
    if parcelas.empty:
        st.info("Não há parcelas deste plano no período selecionado.")
    formatos = {col: st.column_config.NumberColumn(format="R$ %.2f") for col in parcelas if "(R$)" in col}
    formatos["Vencimento"] = st.column_config.DateColumn(format="DD/MM/YYYY")
    formatos["Total da parcela (R$)"] = st.column_config.NumberColumn("Total da parcela (R$)",
        format="R$ %.2f", help="Soma da amortização base, correção monetária paga, juros, seguros, tarifas e despesas.")
    st.dataframe(parcelas, hide_index=True, width="stretch", height=460, column_config=formatos)
    st.caption("Total da parcela = amortização base + correção monetária paga + juros + seguros + tarifas e despesas. O saldo é informativo e fica fora dessa soma.")
    st.caption("A correção paga é a parte da atualização que compõe aquele pagamento. No banco, ela também pode incluir correção anterior incorporada ao saldo no repasse. A atualização integral do saldo aparece no cronograma técnico abaixo.")
    st.markdown("**Comparação dos totais por mês**")
    exibir = df if ano == "Todos" else df[df["Mês"].dt.year == int(ano)]
    st.dataframe(exibir, hide_index=True, width="stretch", height=320, column_config={
        "Mês": st.column_config.DateColumn(format="MM/YYYY"),
        "Construtora (R$)": st.column_config.NumberColumn(format="R$ %.2f"),
        rotulo_banco: st.column_config.NumberColumn(format="R$ %.2f")})
    st.caption("A correção continua nos meses futuros usando as médias escolhidas. Por isso a prestação pode subir com o indexador, mesmo no SAC. Os valores passados desta tela são simulados; não substituem seu extrato.")
    arquivos_resultado(r)
    notas_resultado(r)
    with st.expander("Cronograma técnico: índices e atualização do saldo"):
        k = st.selectbox("Cronograma", ["construtora", "banco_referencia", "banco_escolhido"],
            format_func=lambda x: r["cenarios"][x].nome, key="cenario_tabela")
        st.dataframe(pd.DataFrame(linhas_exportaveis(r["cenarios"][k])), hide_index=True, width="stretch", height=380)


def quadro_estudo(linhas, nome):
    return pd.DataFrame([{"Opção": "Manter construtora" if x["acao"] == "Manter construtora" else f"Após {x['apos_parcela']} parcelas",
        f"Primeiro mês em {nome}": date.fromisoformat(x["primeira_banco"]).strftime("%m/%Y") if x["primeira_banco"] else "—",
        "Meses no banco": x["prazo_banco"], "Total da compra": reais(x["total"]),
        "Valor financiado": reais(x["principal_banco"]), "À vista no repasse": reais(x["complemento_a_vista"]),
        "Primeira bancária": reais(x["primeira_prestacao"]),
        "Dentro dos limites": "Sim" if x["elegivel"] else "Não", "Último desembolso": date.fromisoformat(x["termino"]).strftime("%m/%Y")} for x in linhas])


def tela_estudo(r):
    st.subheader("Qual mês de transferência tem a menor soma?")
    r = escolher_banco(r)
    if r is None:
        return
    c, b, ix = (r[k] for k in ("contrato", "banco", "indices"))
    nome = b.instituicao
    st.write(f"O estudo paga a construtora até cada mês, transfere o saldo corrigido e soma os pagamentos anteriores com as prestações futuras de {nome}. Continuar na construtora também participa da comparação.")
    criterio = st.radio("Como comparar os prazos?", ["Mesmo término do contrato", "Prazo bancário fixo"],
        format_func=lambda x: "Terminar junto com a construtora" if x.startswith("Mesmo") else f"Usar sempre {b.prazo_meses} meses em {nome}", key="criterio_estudo")
    with st.expander("Aplicar limites de caixa e crédito — opcional"):
        inicio = int(inteiro("Parcelas pós-chaves já pagas", "inicio_estudo", 0, 0, 99))
        limite = moeda_input("Máximo mensal antes do repasse (R$)", "limite_mensal")
        minimo = moeda_input("Crédito mínimo aceito pelo banco (R$)", "credito_minimo")
        st.caption("Zero deixa sem limite. O teto mensal considera pagamentos à construtora após as parcelas já pagas; não verifica a capacidade de pagar o banco.")
    if limite is None or minimo is None:
        st.info("Use zero nos limites que não quiser aplicar.")
        return
    restr = RestricoesEstudo(inicio, dinheiro(limite), dinheiro(minimo))
    if asdict(r["limites"]) != asdict(restr):
        r["estudo"], r["limites"] = estudar_momentos(c, b, ix, restr, r["perfil"].avaliacao_usada(c)), restr
    linhas = [x for x in r["estudo"] if x["criterio"] == criterio]
    melhor = melhor_momento(r["estudo"], criterio)
    if melhor is None:
        st.warning("Nenhuma opção atende aos limites. Ajuste os limites para continuar.")
    else:
        momento = "Manter a construtora" if melhor["acao"] == "Manter construtora" else ("Antes da primeira das 100 parcelas" if melhor["apos_parcela"] == 0 else f"Transferir após a parcela {melhor['apos_parcela']}")
        with st.container(border=True):
            st.markdown(f"**{momento}**")
            a, d = st.columns(2)
            a.metric("Menor soma estimada da compra", reais(melhor["total"]))
            d.metric("Redução frente à construtora", reais(melhor["economia_construtora"]))
            if melhor["acao"] == "Transferir":
                st.write(f"Primeira prestação em **{date.fromisoformat(melhor['primeira_banco']):%m/%Y}**; crédito de **{reais(melhor['principal_banco'])}** em **{melhor['prazo_banco']} meses**"
                         + (f"; **{reais(melhor['complemento_a_vista'])}** à vista no repasse, por causa da cota." if melhor["complemento_a_vista"] else "."))
        st.caption("Melhor momento dentro das hipóteses e dos limites informados. Prazos maiores podem reduzir a prestação e aumentar o total.")
    transferencias = [x for x in linhas if x["acao"] == "Transferir"]
    if transferencias:
        dados = pd.DataFrame([{"Parcelas pagas": x["apos_parcela"], "Total estimado": float(x["total"]),
            "Dentro dos limites": "Sim" if x["elegivel"] else "Não", "Crédito estimado": float(x["principal_banco"])}
            for x in transferencias])
        curva = alt.Chart(dados).mark_line(color="#6654B0", strokeWidth=2.5).encode(
            x=alt.X("Parcelas pagas:Q", title="Mensais pagas antes de transferir"),
            y=alt.Y("Total estimado:Q", title="Soma total até quitar (R$)", scale=alt.Scale(zero=False), axis=alt.Axis(labelExpr=EIXO_MILHAR)),
            tooltip=["Parcelas pagas:Q", alt.Tooltip("Total estimado:Q", format=",.2f"), alt.Tooltip("Crédito estimado:Q", format=",.2f"), "Dentro dos limites:N"])
        pontos = alt.Chart(dados).mark_point(size=25).encode(x="Parcelas pagas:Q", y="Total estimado:Q",
            color=alt.Color("Dentro dos limites:N", scale=alt.Scale(domain=["Sim", "Não"], range=["#248C89", "#D0D0DA"]), legend=alt.Legend(orient="bottom")))
        base = next(x["total"] for x in linhas if x["acao"] == "Manter construtora")
        ref = alt.Chart(pd.DataFrame({"Construtora": [float(base)]})).mark_rule(color="#D58435", strokeDash=[5, 5]).encode(y="Construtora:Q")
        st.altair_chart((curva + pontos + ref).properties(height=300), width="stretch")
        st.caption("Linha tracejada: manter a construtora. Pontos cinza: fora dos limites informados.")
    melhores = sorted((x for x in linhas if x["elegivel"]), key=lambda x: x["total"])[:5]
    if melhores:
        st.markdown("**As cinco menores somas**")
        st.dataframe(quadro_estudo(melhores, nome), hide_index=True, width="stretch")
    with st.expander("Conferir todos os meses testados"):
        st.dataframe(quadro_estudo(linhas, nome), hide_index=True, width="stretch", height=380)
    arquivos_resultado(r)
    notas_resultado(r)


def explicacao_modelo(r):
    with st.expander("Entenda as hipóteses usadas nesta estimativa"):
        c, b, ix = r["contrato"], r["banco"], r["indices"]
        st.write("Construtora: entrada, mensais e reforços reduzem a dívida. A correção é distribuída proporcionalmente no que ainda está em aberto. Os juros são simples: a taxa mensal é multiplicada pelos meses decorridos, sem capitalização anual.")
        st.write(f"{b.instituicao}: sistema {b.sistema}, com o saldo corrigido todo mês por {b.indexador} e juros sobre o saldo corrigido. "
                 "No SAC a amortização é o saldo corrigido dividido pelo prazo restante; na Price a prestação é recalculada sobre o saldo corrigido e o prazo restante. "
                 "A inflação futura é estimada pela média mensal escolhida e pode aumentar as prestações.")
        st.write("Seguro deste banco: " + ("o da simulação oficial informada em Comparar bancos (MIP proporcional ao saldo e DFI fixo)."
                 if b.seguro_modo == "por_banco" else
                 "estimativa geral, com DFI proporcional ao imóvel e MIP proporcional ao saldo, tirada de uma proposta real. Não reproduz faixas etárias nem a apólice do banco; "
                 "com a simulação do banco em mãos, informe o seguro dele em Comparar bancos."))
        st.caption(f"Correção da construtora: {c.ordem_correcao} dos pagamentos. Defasagens em meses: INCC {ix.defasagem_incc if ix.defasagem_incc is not None else ix.defasagem}, IPCA construtora {ix.defasagem}, IPCA banco {ix.defasagem_banco if ix.defasagem_banco is not None else ix.defasagem}, TR banco {ix.defasagem_tr}. O marco conta como primeiro mês de juros.")
        st.write("Explicações do Inter sobre SAC, correção e seguros, que valem como referência geral:")
        for rotulo, url in FONTES_INTER.items():
            st.markdown(f"- [{rotulo}]({url})")
        st.download_button("Baixar todos os dados (.zip)", pacote_resultados(c, b, ix, r["origem"], r["cenarios"], r["estudo"], r["limites"]),
            "resultados_financiamento.zip", "application/zip", key="baixar_resultados")


# TELA COMPARAR BANCOS
COLUNAS_BANCOS = ["Comparar", "Banco / linha", "Indexador", "Taxa (% a.a.)", "Tipo da taxa", "Sistema",
                  "Prazo (meses)", "Cota máx. (%)", "Tarifa mensal (R$)", "Despesas financiadas (R$)"]
TIPOS_TAXA = {"Efetiva": "efetiva", "Nominal": "nominal"}
EIXO_MILHAR = "replace(format(datum.value, ',.0f'), regexp(',', 'g'), '.')"


def _vazio(valor) -> bool:
    return valor is None or (isinstance(valor, float) and pd.isna(valor)) or valor is pd.NaT


def limpar_registros(registros) -> list[dict]:
    """Remove NaN de linhas recém-criadas no editor, para salvar e comparar."""
    return [{k: None if _vazio(v) else (v.item() if hasattr(v, "item") else v) for k, v in r.items()}
            for r in registros or []]


def linhas_bancos(ofertas) -> list[dict]:
    return [{"Comparar": bool(o.ativo), "Banco / linha": o.nome, "Indexador": o.indexador,
             "Taxa (% a.a.)": float(o.taxa_pct), "Tipo da taxa": o.tipo_taxa.capitalize(), "Sistema": o.sistema,
             "Prazo (meses)": int(o.prazo_meses), "Cota máx. (%)": float(o.cota_pct),
             "Tarifa mensal (R$)": float(o.tarifa_mensal),
             "Despesas financiadas (R$)": float(o.despesas_financiadas)} for o in ofertas]


def ofertas_da_tabela(registros, pesquisadas, seguros=None) -> tuple[list[OfertaBanco], list[str]]:
    """Converte a tabela editada em ofertas válidas e devolve avisos das linhas ignoradas.

    A forma de operar (sistemas oferecidos, prazo máximo, exigências da linha) acompanha o
    nome do banco pesquisado, mesmo quando você troca a taxa pela da sua proposta.
    """
    referencia = {o.nome: o for o in pesquisadas}
    ofertas, avisos, usados = [], [], set()
    proprio = {}
    for r in limpar_registros(seguros):
        alvo = str(r.get("Banco / linha") or "").strip()
        valores = [r.get("MIP na simulação (R$)"), r.get("DFI na simulação (R$)"), r.get("Valor financiado na simulação (R$)")]
        if not alvo and all(v is None for v in valores):
            continue
        try:
            if not alvo or any(v is None for v in valores):
                raise ValueError(f"Seguro de {alvo or 'banco sem nome'}: preencha banco, MIP, DFI e valor financiado da simulação.")
            proprio[alvo] = seguro_da_simulacao(*valores)
        except (ValueError, TypeError, InvalidOperation) as exc:
            avisos.append(str(exc))
    for n, r in enumerate(limpar_registros(registros), 1):
        nome = str(r.get("Banco / linha") or "").strip()
        taxa = r.get("Taxa (% a.a.)")
        if not nome and taxa is None:
            continue
        try:
            if not nome:
                raise ValueError(f"Linha {n}: informe o nome do banco ou da linha.")
            if taxa is None:
                raise ValueError(f"{nome}: informe a taxa anual.")
            taxa = decimal(taxa).quantize(Decimal("0.0001"), rounding=ROUND_HALF_UP)
            indexador = r.get("Indexador") or "TR"
            tipo = TIPOS_TAXA.get(str(r.get("Tipo da taxa") or "Efetiva"))
            sistema = r.get("Sistema") or "SAC"
            prazo = r.get("Prazo (meses)")
            prazo = 240 if prazo is None else prazo
            if float(prazo) != int(prazo):
                raise ValueError(f"{nome}: o prazo deve ser um número inteiro de meses.")
            cota = r.get("Cota máx. (%)")
            cota = Decimal("80") if cota is None else decimal(cota).quantize(Decimal("0.01"))
            tarifa = dinheiro(r.get("Tarifa mensal (R$)") or 0)
            despesas = dinheiro(r.get("Despesas financiadas (R$)") or 0)
            ativo = True if r.get("Comparar") is None else bool(r.get("Comparar"))
            p = referencia.get(nome)
            if p and (p.indexador, p.tipo_taxa, decimal(p.taxa_pct)) == (indexador, tipo, taxa):
                origem, observacao, fontes = p.referencia, p.observacao, p.fontes
            elif p:
                origem = f"Alterada por você (pesquisa: {p.indexador} + {p.taxa_descrita})"
                observacao, fontes = "", ()
            else:
                origem, observacao, fontes = "Informada por você", "", ()
            oferta = OfertaBanco(
                nome=_unico(nome, usados), indexador=indexador, taxa_pct=taxa, tipo_taxa=tipo, prazo_meses=int(prazo),
                tarifa_mensal=tarifa, despesas_financiadas=despesas, ativo=ativo, referencia=origem,
                observacao=observacao, fontes=fontes, sistema=sistema, cota_pct=cota,
                prazo_max=p.prazo_max if p else 420, sistemas=p.sistemas if p else "", opera=p.opera if p else "",
                fontes_opera=p.fontes_opera if p else (), confirmado=p.confirmado if p else True,
                renda_min=p.renda_min if p else ZERO, renda_max=p.renda_max if p else ZERO,
                imovel_max=p.imovel_max if p else ZERO,
                seguro_mip_pct=proprio.get(nome, (ZERO, ZERO))[0], seguro_dfi=proprio.get(nome, (ZERO, ZERO))[1])
            oferta.validar()
            ofertas.append(oferta)
        except (ValueError, TypeError, InvalidOperation) as exc:
            avisos.append(str(exc))
    for alvo in proprio:
        if alvo not in [str(r.get("Banco / linha") or "").strip() for r in limpar_registros(registros)]:
            avisos.append(f"Seguro informado para '{alvo}', que não está na tabela de bancos: confira o nome.")
    return ofertas, avisos


def bancos_salvos(registros) -> list[dict]:
    """Valida a tabela de bancos de um arquivo salvo; ignora o que não reconhecer.

    Arquivos da versão 6.0 não tinham sistema nem cota: entram como SAC e sem limite de cota.
    """
    linhas = []
    for r in registros if isinstance(registros, list) else []:
        try:
            nome = str(r.get("Banco / linha") or "").strip()
            if not nome:
                continue
            linhas.append({
                "Comparar": r.get("Comparar") is not False, "Banco / linha": nome,
                "Indexador": r.get("Indexador") if r.get("Indexador") in INDEXADORES else "TR",
                "Taxa (% a.a.)": float(decimal(r.get("Taxa (% a.a.)"))),
                "Tipo da taxa": r.get("Tipo da taxa") if r.get("Tipo da taxa") in TIPOS_TAXA else "Efetiva",
                "Sistema": r.get("Sistema") if r.get("Sistema") in SISTEMAS else "SAC",
                "Prazo (meses)": int(r.get("Prazo (meses)") or 240),
                "Cota máx. (%)": float(decimal(r.get("Cota máx. (%)") or 0)),
                "Tarifa mensal (R$)": float(decimal(r.get("Tarifa mensal (R$)") or 0)),
                "Despesas financiadas (R$)": float(decimal(r.get("Despesas financiadas (R$)") or 0)),
            })
        except (ValueError, TypeError, AttributeError):
            continue
    return linhas


def consolidar_bancos():
    for nome in ("bancos", "seguros"):
        if nome + "_atual" in st.session_state:
            st.session_state[nome + "_base"] = limpar_registros(st.session_state[nome + "_atual"])
    st.session_state["bancos_versao"] = st.session_state.get("bancos_versao", 0) + 1


def restaurar_bancos():
    linhas, seguros = linhas_bancos(ofertas_pesquisadas()), seguros_pesquisados()
    st.session_state.update(bancos_base=linhas, bancos_atual=linhas, seguros_base=seguros, seguros_atual=seguros,
                            bancos_versao=st.session_state.get("bancos_versao", 0) + 1)


COLUNAS_SEGUROS = ["Banco / linha", "MIP na simulação (R$)", "DFI na simulação (R$)", "Valor financiado na simulação (R$)"]


def editor_seguros(nomes):
    """Seguro de cada banco, copiado da simulação oficial. Sem linha, vale a estimativa geral."""
    df = pd.DataFrame(st.session_state.get("seguros_base", []), columns=COLUNAS_SEGUROS)
    df = df.astype({"Banco / linha": "object", "MIP na simulação (R$)": "float64", "DFI na simulação (R$)": "float64",
                    "Valor financiado na simulação (R$)": "float64"}) if len(df) else df
    editado = st.data_editor(
        df, num_rows="dynamic", hide_index=True, width="stretch",
        key=f"ed_seguros_{st.session_state.get('bancos_versao', 0)}",
        column_config={
            "Banco / linha": st.column_config.SelectboxColumn("Banco / linha", options=nomes, required=True, width=220,
                help="Escolha uma linha da tabela de bancos."),
            "MIP na simulação (R$)": st.column_config.NumberColumn("MIP na simulação (R$)", min_value=0.0, step=1.0, format="%.2f",
                required=True, help="Seguro de morte e invalidez da primeira parcela, como aparece na simulação do banco."),
            "DFI na simulação (R$)": st.column_config.NumberColumn("DFI na simulação (R$)", min_value=0.0, step=1.0, format="%.2f",
                required=True, help="Seguro de danos físicos ao imóvel da primeira parcela."),
            "Valor financiado na simulação (R$)": st.column_config.NumberColumn("Valor financiado na simulação (R$)", min_value=1.0,
                step=1000.0, format="%.2f", required=True, help="Serve para converter o MIP em percentual do saldo."),
        })
    st.session_state["seguros_atual"] = editado.to_dict("records")


def editor_bancos():
    df = pd.DataFrame(st.session_state.get("bancos_base", []), columns=COLUNAS_BANCOS)
    df = df.astype({"Comparar": "bool", "Banco / linha": "object", "Indexador": "object", "Taxa (% a.a.)": "float64",
                    "Tipo da taxa": "object", "Sistema": "object", "Prazo (meses)": "float64", "Cota máx. (%)": "float64",
                    "Tarifa mensal (R$)": "float64", "Despesas financiadas (R$)": "float64"}) if len(df) else df
    editado = st.data_editor(
        df, num_rows="dynamic", hide_index=True, width="stretch", height=min(680, 42 + 35 * (len(df) + 1)),
        key=f"ed_bancos_{st.session_state.get('bancos_versao', 0)}",
        column_config={
            "Comparar": st.column_config.CheckboxColumn("Usar", default=True, width=52,
                help="Desmarque para tirar o banco do ranking sem apagar a linha."),
            "Banco / linha": st.column_config.TextColumn("Banco / linha", width=170, required=True),
            "Indexador": st.column_config.SelectboxColumn("Índice", options=list(INDEXADORES), default="TR",
                required=True, width=88, help="Índice que corrige o saldo devedor todo mês."),
            "Taxa (% a.a.)": st.column_config.NumberColumn("Taxa % a.a.", min_value=0.0, max_value=100.0,
                step=0.01, format="%.2f", required=True, width=92, help="Taxa anual como o banco divulga, sem o indexador."),
            "Tipo da taxa": st.column_config.SelectboxColumn("Tipo", options=list(TIPOS_TAXA), default="Efetiva",
                required=True, width=82, help="Efetiva é convertida para a nominal equivalente antes do cálculo mensal."),
            "Sistema": st.column_config.SelectboxColumn("Sistema", options=list(SISTEMAS), default="SAC",
                required=True, width=82, help="SAC: amortização constante, prestação decrescente. Price: prestação nivelada, mais juros no total. Veja abaixo quais bancos oferecem cada um; na Caixa, a Price tem cota de 70%."),
            "Prazo (meses)": st.column_config.NumberColumn("Meses", min_value=1, max_value=420, step=1,
                default=240, format="%d", width=68, help="Prazo em meses, usado na opção 'Prazo de cada banco'."),
            "Cota máx. (%)": st.column_config.NumberColumn("Cota %", min_value=0.0, max_value=100.0, step=5.0,
                default=80.0, format="%.0f", width=68, help="Crédito máximo em % da avaliação do imóvel. Zero: sem limite."),
            "Tarifa mensal (R$)": st.column_config.NumberColumn("Tarifa/mês", min_value=0.0, step=1.0,
                default=25.0, format="%.2f", width=90, help="Tarifa mensal de administração, em reais."),
            "Despesas financiadas (R$)": st.column_config.NumberColumn("Despesas", min_value=0.0,
                step=100.0, default=5000.0, format="%.2f", width=92, help="Somadas ao saldo de quitação no crédito deste banco (avaliação, registro, ITBI, se financiados)."),
        })
    st.session_state["bancos_atual"] = editado.to_dict("records")
    return editado


def tema_escuro() -> bool:
    try:
        return st.context.theme.type == "dark"
    except Exception:
        return False


def cores_das_opcoes(ranking) -> dict[str, str]:
    """Cor fixa por linha da tabela (não pela posição no ranking).

    São oito matizes. Da 9ª linha em diante o matiz se repete e o gráfico de linhas
    usa traço pontilhado, de modo que cor + traço continuam identificando cada banco.
    """
    escuro = tema_escuro()
    paleta = CORES_SERIES["dark" if escuro else "light"]
    cores = {"Construtora": "#a3a3a3" if escuro else "#6b6b6b"}
    for r in sorted((x for x in ranking if x["oferta"]), key=lambda x: x["ordem"]):
        if r["ordem"] < 2 * len(paleta):
            cores[r["opcao"]] = paleta[r["ordem"] % len(paleta)]
    return cores


def tracos_das_opcoes(ranking) -> dict[str, list[int]]:
    tracos = {"Construtora": [6, 4]}
    for r in ranking:
        if r["oferta"]:
            tracos[r["opcao"]] = [2, 3] if r["ordem"] >= len(CORES_SERIES["light"]) else [1, 0]
    return tracos


def reais_sinal(valor) -> str:
    valor = dinheiro(valor)
    return reais(valor) if valor >= 0 else "− " + reais(-valor)


def podio(ranking, por_vp=False):
    medalhas = ["1º lugar · menor " + ("valor presente" if por_vp else "soma"), "2º lugar", "3º lugar"]
    cartoes = []
    for i, r in enumerate(ranking[:3]):
        valor, economia = (r["valor_presente"], r["economia_vp"]) if por_vp else (r["total"], r["economia"])
        if r["tipo"] == "Construtora":
            detalhe = "Referência da comparação · sem repasse"
        elif economia >= 0:
            detalhe = f"Economiza <b>{reais(economia)}</b> frente à construtora"
        else:
            detalhe = f"Custa <b>{reais(-economia)}</b> a mais que a construtora"
        linha = (f"{html.escape(r['indexador'])} + {html.escape(r['taxa_informada'])} · {r['sistema']} · {r['prazo']} meses"
                 if r["tipo"] == "Banco" else f"{r['prazo']} mensais restantes")
        extra = f'<div class="detalhe">À vista no repasse: <b>{reais(r["complemento"])}</b></div>' if r["complemento"] else ""
        cartoes.append(
            f'<div class="cartao{" primeiro" if i == 0 else ""}"><div class="posicao">{medalhas[i]}</div>'
            f'<div class="nome">{html.escape(r["opcao"])}</div><div class="total">{reais(valor)}</div>'
            f'<div class="detalhe">{linha}</div><div class="detalhe">{detalhe}</div>'
            f'<div class="detalhe">1ª prestação: <b>{reais(r["primeira_prestacao"])}</b></div>{extra}</div>')
    st.markdown(f'<div class="podio">{"".join(cartoes)}</div>', unsafe_allow_html=True)


def grafico_totais(ranking, cores):
    escuro = tema_escuro()
    dados = pd.DataFrame([{"Opção": r["opcao"], "Total": float(r["total"]), "Soma total": reais(r["total"]),
        "Grupo": "Construtora (referência)" if r["tipo"] == "Construtora" else "Banco",
        "Frente à construtora": "—" if r["tipo"] == "Construtora" else reais_sinal(r["economia"])} for r in ranking])
    ordem = [r["opcao"] for r in ranking]
    base = alt.Chart(dados).encode(
        y=alt.Y("Opção:N", sort=ordem, title=None, axis=alt.Axis(labelLimit=220)),
        x=alt.X("Total:Q", title="Soma total da compra (R$)", axis=alt.Axis(labelExpr=EIXO_MILHAR, tickCount=6),
                scale=alt.Scale(domainMax=float(max(dados["Total"])) * 1.16)))
    barras = base.mark_bar(cornerRadiusTopRight=4, cornerRadiusBottomRight=4, size=22).encode(
        color=alt.Color("Grupo:N", scale=alt.Scale(domain=["Banco", "Construtora (referência)"],
            range=[CORES_SERIES["dark" if escuro else "light"][0], cores["Construtora"]]),
            legend=alt.Legend(orient="bottom", title=None)),
        tooltip=["Opção:N", "Soma total:N", alt.Tooltip("Frente à construtora:N", title="Economia frente à construtora")])
    rotulos = base.mark_text(align="left", dx=6, fontSize=12, color="#efefef" if escuro else "#191919").encode(text="Soma total:N")
    st.altair_chart((barras + rotulos).properties(height=max(220, 38 * len(ordem) + 70)), width="stretch")


def grafico_evolucao(ranking, corte, escolhidas, cores):
    tracos = tracos_das_opcoes(ranking)
    registros = []
    for r in ranking:
        if r["opcao"] in escolhidas and r["opcao"] in cores:
            for x in valores_mensais(r["cenario"], corte):
                registros.append({"Mês": pd.Timestamp(x["Mês"]), "Opção": r["opcao"],
                                  "Pagamento": float(x["Pagamento"]), "Desembolso": reais(x["Pagamento"])})
    if not registros:
        st.info("Escolha ao menos uma opção para ver a evolução das parcelas.")
        return
    nomes = [n for n in cores if n in escolhidas]
    valores = sorted(x["Pagamento"] for x in registros)
    mediana = valores[len(valores) // 2]
    teto = max(v for v in valores if v <= 3 * mediana) * 1.12 if mediana > 0 else max(valores) or 1.0
    piso = min(valores) * 0.85
    pico = max(valores)
    base = alt.Chart(pd.DataFrame(registros)).encode(
        x=alt.X("Mês:T", title=None, axis=alt.Axis(format="%Y", tickCount="year", labelOverlap=True)),
        y=alt.Y("Pagamento:Q", title="Desembolso no mês (R$)", axis=alt.Axis(labelExpr=EIXO_MILHAR),
                scale=alt.Scale(domain=[piso, teto], clamp=True, zero=False, nice=False)),
        color=alt.Color("Opção:N", scale=alt.Scale(domain=nomes, range=[cores[n] for n in nomes]),
                        legend=alt.Legend(orient="bottom", title=None, columns=3, symbolType="stroke", symbolStrokeWidth=3, labelLimit=260)),
        strokeDash=alt.StrokeDash("Opção:N", legend=None, scale=alt.Scale(domain=nomes,
            range=[tracos.get(n, [1, 0]) for n in nomes])))
    linhas = base.mark_line(strokeWidth=2)
    alvos = base.mark_point(size=110, opacity=0).encode(
        tooltip=[alt.Tooltip("Mês:T", format="%m/%Y", title="Mês"), "Opção:N", "Desembolso:N"])
    st.altair_chart((linhas + alvos).properties(height=360), width="stretch")
    if pico > teto:
        st.caption(f"Escala limitada a {reais(teto)} para as linhas ficarem legíveis. Há mês acima disso (até {reais(pico)}, "
                   "como o das chaves na construtora): ele aparece cortado no topo e com o valor exato ao passar o mouse.")


def tabela_ranking(ranking):
    return pd.DataFrame([{
        "#": r["posicao"], "Opção": r["opcao"],
        "Taxa informada": r["taxa_informada"] if r["tipo"] == "Construtora" else f"{r['indexador']} + {r['taxa_informada']}",
        "Sistema": r["sistema"], "Prazo": f"{r['prazo']} meses",
        "Total da compra": reais(r["total"]),
        "Economia frente à construtora": "—" if r["tipo"] == "Construtora" else reais_sinal(r["economia"]),
        "Valor presente": reais(r["valor_presente"]),
        "1ª prestação": reais(r["primeira_prestacao"]), "Maior mês após o repasse": reais(r["maior_mes_pos"]),
        "À vista no repasse": "—" if not r["complemento"] else reais(r["complemento"]),
        "Crédito": "—" if r["tipo"] == "Construtora" else reais(r["credito"]),
        "Atenção": "—" if not r["alertas"] else f"{len(r['alertas'])} ponto(s)",
        "Origem da taxa": r["referencia"],
    } for r in ranking])


def ficha_bancos(ofertas):
    """Como cada banco opera: o que foi confirmado e de onde veio."""
    st.dataframe(pd.DataFrame([{
        "Banco / linha": o.nome, "Sistemas que oferece": o.sistemas or "Informado por você",
        "Indexador": o.indexador, "Cota máxima": f"{o.cota_pct:.0f}% da avaliação" if o.cota_pct else "sem limite",
        "Prazo máximo": f"{o.prazo_max} meses",
        "Confirmado no banco": "Sim" if o.confirmado and o.opera else ("Não" if o.opera else "—"),
    } for o in ofertas]), hide_index=True, width="stretch", height=42 + 35 * len(ofertas))
    st.caption(REGRAS_GERAIS)
    st.markdown(" · ".join(f"[{rotulo}]({url})" for rotulo, url in FONTES_REGRAS))
    for o in ofertas:
        if o.opera:
            st.markdown(f"**{o.nome}.** {o.opera}" + ("" if o.confirmado else " *Não confirmado em página do banco.*"))
            if o.fontes_opera:
                st.markdown(" · ".join(f"[{rotulo}]({url})" for rotulo, url in o.fontes_opera))


def tela_multibancos(r):
    st.subheader("Construtora × todos os bancos")
    st.write("Todos os bancos recebem o **mesmo saldo de quitação** no mês de repasse escolhido. "
             "Mudam a taxa, o indexador, o sistema de amortização, a cota, o prazo e os custos de cada um.")
    a, d = st.columns([1, 1.4])
    with a:
        r = campo_corte(r)
    with d:
        modo = st.radio("Prazo no banco", ["Mesmo término da construtora", "Prazo de cada banco"],
                        horizontal=True, key="modo_multibancos",
                        help="No mesmo término, todo banco usa as mensais que restariam na construtora. É a comparação mais justa da soma nominal.")
    c, modelo, ix = (r[k] for k in ("contrato", "modelo", "indices"))
    mesmo_termino = modo.startswith("Mesmo")
    estado = estado_da_divida(c, ix, modelo.apos_parcela)
    st.markdown(
        '<div class="faixa">'
        f'<div class="item"><div class="rotulo">Saldo para quitar a construtora</div><div class="valor">{reais(estado.saldo)}</div></div>'
        f'<div class="item"><div class="rotulo">Corte do repasse</div><div class="valor">{estado.data:%m/%Y}</div></div>'
        f'<div class="item"><div class="rotulo">Primeira prestação no banco</div><div class="valor">{vencimento(c.primeira_pos, modelo.apos_parcela):%m/%Y}</div></div>'
        f'<div class="item"><div class="rotulo">Projeção ao mês · IPCA / TR</div><div class="valor">{pct_br(ix.ipca_mensal * 100, 3)} / {pct_br(ix.tr_mensal * 100, 3)}</div></div>'
        '</div>', unsafe_allow_html=True)

    with st.container(border=True):
        st.markdown("**Bancos, taxas e forma de operar**")
        st.caption(f"Taxas mínimas divulgadas, pesquisadas em {TAXAS_BANCOS_PESQUISA}. Edite qualquer célula com a sua proposta, desmarque bancos "
                   "ou adicione linhas no fim. As duas linhas do Sicoob vêm do simulador oficial. Poupex e Sicredi vêm desmarcados: trazem só a "
                   "média contratada no Banco Central, que no Sicoob ficou bem abaixo da simulação real.")
        editor_bancos()
        a, d = st.columns([1, 2.2])
        a.button("Restaurar bancos pesquisados", key="restaurar_bancos", on_click=restaurar_bancos, width="stretch")
        d.caption("Taxa efetiva é convertida para a nominal equivalente (12 × taxa mensal). Sistema e cota começam com o que cada banco pratica. "
                  "Despesas financiadas de R$ 5.000,00 são uma hipótese igual para todos.")
        with st.expander("Seguro de cada banco, copiado da simulação oficial — opcional"):
            st.caption("O seguro muda bastante de banco para banco. Quando você tiver a simulação de um banco, copie o MIP e o DFI da primeira "
                       "parcela e o valor financiado: o app passa a usar esses números para ele (MIP proporcional ao saldo, DFI fixo). "
                       "Bancos sem linha aqui usam a estimativa geral de Meu contrato, que tende a superestimar.")
            editor_seguros([str(x.get("Banco / linha")) for x in limpar_registros(st.session_state.get("bancos_atual", [])) if x.get("Banco / linha")])
    ofertas, avisos = ofertas_atuais()
    for aviso in avisos:
        st.warning(aviso)
    with st.expander("Como cada banco opera: SAC ou Price, cota, prazo e fontes"):
        ficha_bancos(ofertas)

    with st.container(border=True):
        st.markdown("**Seu perfil e o imóvel**")
        a, d, e, f = st.columns(4)
        with a:
            moeda_input("Avaliação do imóvel (R$)", "perfil_avaliacao", 0,
                "Valor que o banco deve atribuir ao imóvel na entrega. Zero usa o preço de compra, que é a hipótese mais prudente.")
        with d:
            moeda_input("Renda familiar bruta (R$/mês)", "perfil_renda", 0,
                "Opcional. Serve para conferir o limite de 30% da renda e as faixas do Minha Casa, Minha Vida. Zero: não verificar.")
        with e:
            inteiro("Idade do comprador mais velho", "perfil_idade", 0, 0, 100,
                "Opcional. Idade + prazo não pode passar de 80 anos e 6 meses. Zero: não verificar.")
        with f:
            st.number_input("Taxa para valor presente (% a.a.)", min_value=0.0, max_value=100.0, step=0.25, format="%.2f",
                value=None if "perfil_desconto" in st.session_state else 4.72, key="perfil_desconto",
                help="Traz os pagamentos futuros à data do corte. O padrão é o IPCA projetado (valores em poder de compra de hoje). "
                     "Use o rendimento líquido das suas aplicações para medir custo de oportunidade.")
        st.checkbox("Aplicar a cota máxima de cada banco: o que passar da cota é pago à vista no repasse", key="perfil_cota",
                    value=None if "perfil_cota" in st.session_state else True)
    try:
        perfil = perfil_atual()
        perfil.validar()
    except (ValueError, TypeError, InvalidOperation) as exc:
        st.info(f"Complete os campos do perfil: {exc}")
        return
    if not any(o.ativo for o in ofertas):
        st.info("Marque ao menos um banco na coluna Usar para montar o ranking.")
        return
    rotulo_ordem = st.radio("Ordenar o ranking por", list(ORDENS_RANKING), horizontal=True, key="ordem_ranking")
    ordenar = ORDENS_RANKING[rotulo_ordem]
    assinatura = (r["assinatura"], mesmo_termino, ordenar, json.dumps([asdict(o) for o in ofertas] + [asdict(perfil)], default=str, sort_keys=True))
    if r.get("multibancos_assinatura") != assinatura:
        try:
            falhas = []
            with st.spinner("Simulando cada banco…"):
                r["multibancos"] = comparar_bancos(c, modelo, ix, ofertas, mesmo_termino, perfil, ordenar, falhas)
            r["multibancos_falhas"] = falhas
            r["multibancos_assinatura"] = assinatura
        except (ValueError, ArithmeticError, TypeError, InvalidOperation) as exc:
            st.error(f"Não foi possível comparar os bancos: {exc}")
            return
    ranking = r["multibancos"]
    for falha in r.get("multibancos_falhas", []):
        st.warning(f"Fora do ranking: {falha}")
    construtora = next(x for x in ranking if x["tipo"] == "Construtora")
    bancos = [x for x in ranking if x["tipo"] == "Banco"]
    if not bancos:
        st.info("Nenhum banco pôde ser simulado com as condições atuais.")
        return
    por_vp = ordenar == "vp"

    st.markdown("#### Ranking " + ("pelo valor presente" if por_vp else "pela soma total da compra"))
    podio(ranking, por_vp)
    melhor = ranking[0]
    medida, economia = ("valor presente", "economia_vp") if por_vp else ("soma", "economia")
    if melhor["tipo"] == "Construtora":
        st.info(f"Neste cenário, continuar na construtora tem o menor {medida}. O banco mais próximo é "
                f"{bancos[0]['opcao']}, que custa {reais(-bancos[0][economia])} a mais.")
    else:
        st.success(f"{melhor['opcao']}: menor {medida} neste cenário, {reais(melhor[economia])} abaixo da construtora.")
    menor_parcela = min(bancos, key=lambda x: x["primeira_prestacao"])
    st.caption(f"Menor primeira prestação entre os bancos: {menor_parcela['opcao']}, com {reais(menor_parcela['primeira_prestacao'])}. "
               f"Na construtora, a próxima mensal é de {reais(construtora['primeira_prestacao'])} e o maior mês após o corte soma "
               f"{reais(construtora['maior_mes_pos'])}, contando chaves ainda em aberto. "
               "Menor soma não significa menor prestação: prazos longos aliviam o mês e aumentam o total.")
    st.dataframe(tabela_ranking(ranking), hide_index=True, width="stretch")
    com_alerta = [x for x in bancos if x["alertas"]]
    if com_alerta:
        with st.expander(f"Pontos de atenção em {len(com_alerta)} banco(s): cota, renda, idade e exigências da linha", expanded=True):
            for x in com_alerta:
                st.markdown(f"**{x['opcao']}** — " + "; ".join(x["alertas"]) + ".")
            if perfil.aplicar_cota:
                st.caption(f"Cota calculada sobre {reais(perfil.avaliacao_usada(c))}"
                           + (" (avaliação informada)." if perfil.avaliacao > 0 else " (preço de compra, pois a avaliação não foi informada).")
                           + " Quem financia menos paga menos juros e por isso aparece com soma menor; compare também o valor à vista e o valor presente.")
    elif not perfil.aplicar_cota:
        acima = [x for x in bancos if x["oferta"].cota_pct and x["credito"] > c.valor_imovel * x["oferta"].cota_pct / 100]
        if acima:
            st.warning("A cota dos bancos está desligada, e o crédito simulado passa da cota de pelo menos um deles sobre o preço de compra. "
                       "Ligue a opção em Seu perfil e o imóvel para ver quanto precisaria ser pago à vista.")

    cores = cores_das_opcoes(ranking)
    aba_total, aba_parcelas = st.tabs(["Total da compra", "Evolução mensal das parcelas"])
    with aba_total:
        grafico_totais(ranking, cores)
        st.caption("Soma nominal de tudo o que é pago do início ao fim: pagamentos anteriores ao repasse, valor à vista no repasse, prestações, seguros, tarifas e despesas.")
    with aba_parcelas:
        opcoes = [x["opcao"] for x in ranking if x["opcao"] in cores]
        padrao = ["Construtora"] + [x["opcao"] for x in bancos if x["opcao"] in cores][:4]
        salvo = st.session_state.get("series_multibancos")
        if salvo is not None and any(n not in opcoes for n in salvo):
            st.session_state["series_multibancos"] = [n for n in salvo if n in opcoes] or padrao
        escolhidas = st.multiselect("Opções no gráfico", opcoes, default=None if "series_multibancos" in st.session_state else padrao,
                                    key="series_multibancos")
        grafico_evolucao(ranking, estado.data, escolhidas, cores)
        st.caption("Desembolso de cada mês depois do repasse. No SAC a amortização é constante e os juros caem; na Price a prestação é nivelada. "
                   "A correção pelo indexador pode fazer a prestação subir nos primeiros anos."
                   + (" O gráfico mostra até dezesseis bancos; os demais aparecem na tabela." if len(opcoes) < len(ranking) else ""))
        with st.expander("Ver os valores mês a mês"):
            mensal = pd.DataFrame([{k: (float(v) if isinstance(v, Decimal) else pd.Timestamp(v)) for k, v in linha.items()}
                                   for linha in parcelas_multibancos(ranking, estado.data)])
            st.dataframe(mensal, hide_index=True, width="stretch", height=360, column_config={
                "Mês": st.column_config.DateColumn(format="MM/YYYY"),
                **{n: st.column_config.NumberColumn(format="R$ %.2f") for n in mensal.columns if n != "Mês"}})

    st.markdown("#### Detalhar um banco")
    a, d = st.columns([1.4, 1])
    alvo = a.selectbox("Banco para ver em detalhe", [x["opcao"] for x in bancos], key="alvo_detalhe", label_visibility="collapsed")
    if d.button("Ver parcelas e melhor mês deste banco", key="ir_detalhe", type="primary", width="stretch"):
        st.session_state["banco_analise"] = alvo
        navegar(TELAS[2])

    st.markdown("#### Baixar a comparação")
    chave_xlsx = ("xlsx",) + assinatura
    if r.get("multibancos_xlsx_assinatura") != chave_xlsx:
        r["multibancos_xlsx"] = exportar_multibancos_xlsx(c, modelo, ix, ranking, estado.data, r["origem"], mesmo_termino, perfil)
        r["multibancos_xlsx_assinatura"] = chave_xlsx
    a, d, e = st.columns(3)
    a.download_button("Excel completo (.xlsx)", r["multibancos_xlsx"], "comparacao_multibancos.xlsx",
        "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet", key="baixar_multibancos_xlsx", width="stretch")
    d.download_button("Ranking (.csv)", csv_brasileiro(ranking_exportavel(ranking)), "ranking_multibancos.csv",
        "text/csv", key="baixar_multibancos_csv", width="stretch")
    e.download_button("Parcelas mês a mês (.csv)", csv_brasileiro(parcelas_multibancos(ranking, estado.data)),
        "parcelas_multibancos.csv", "text/csv", key="baixar_multibancos_parcelas", width="stretch")
    st.caption("O Excel traz ranking, parcelas mês a mês, taxas com fontes, a forma de operar e o cronograma de cada banco. "
               "Em Detalhar um banco há o botão para salvar a simulação inteira (.json).")

    with st.expander("Fontes, datas e tipo de cada taxa", expanded=False):
        st.caption(f"Pesquisa de {TAXAS_BANCOS_PESQUISA}. As taxas anunciadas são mínimas ('a partir de'); a sua proposta pode vir maior. "
                   "Nenhuma taxa foi estimada: quando a fonte não informa se é nominal ou efetiva, isso está dito abaixo.")
        for o in ofertas:
            st.markdown(f"**{o.nome}** — {o.indexador} + {o.taxa_descrita} "
                        f"(nominal usada no cálculo: {pct_br(o.nominal_pct, 4)} a.a.; efetiva: {pct_br(o.efetiva_pct, 4)} a.a.)  \n"
                        f"*{o.referencia}.* {o.observacao} {o.seguro_descrito}")
            if o.fontes:
                st.markdown(" · ".join(f"[{rotulo}]({url})" for rotulo, url in o.fontes))
        st.caption(BANCOS_SEM_LINHA)
    with st.expander("O que esta comparação considera e o que fica de fora"):
        st.write("**Considera:** o mesmo saldo de quitação para todos; o sistema de amortização, o indexador e a cota de cada banco; "
                 "tarifa mensal; despesas financiadas; o seguro da simulação oficial, quando informado, ou a estimativa geral; "
                 "índices reais nos meses publicados e médias nos futuros.")
        st.write("**Fica de fora ou é aproximado:** a taxa da sua proposta (aqui são as mínimas anunciadas); o seguro dos bancos sem simulação "
                 "informada e a variação do MIP com a idade; ITBI, escritura e registro, salvo se lançados como despesa; a tarifa de avaliação do imóvel; descontos por "
                 "relacionamento; o uso de FGTS; e a análise de crédito, que pode reduzir a cota ou negar o financiamento.")
        st.write(f"A TR aplicada é a do mês anterior ao vencimento ({ix.defasagem_tr} mês de defasagem); o IPCA do banco usa "
                 f"{ix.defasagem_banco if ix.defasagem_banco is not None else ix.defasagem} meses. O valor de quitação na construtora depende da "
                 "hipótese de juros decorridos e deve ser confirmado com ela antes de qualquer decisão.")
        st.write("Antes de decidir, peça a simulação oficial de pelo menos três bancos e compare o **CET** (custo efetivo total), que já inclui seguros e tarifas.")
    notas_resultado(r)


ESTILO = """<style>
.block-container{max-width:1180px;padding-top:3.9rem;padding-bottom:3rem}
.hero{background:linear-gradient(120deg,#2B2156 0%,#4B3C94 52%,#1E8C84 100%);border-radius:18px;
  padding:1.55rem 1.8rem 1.35rem;color:#fff;margin-bottom:1rem;box-shadow:0 10px 28px rgba(43,33,86,.22)}
.hero .selo{display:inline-block;font-size:.72rem;letter-spacing:.08em;text-transform:uppercase;
  background:rgba(255,255,255,.16);border-radius:999px;padding:.2rem .7rem;margin-bottom:.55rem}
.hero .titulo{font-size:2.2rem;font-weight:800;letter-spacing:-.035em;line-height:1.1;color:#fff}
.hero .sub{color:rgba(255,255,255,.9);margin-top:.3rem;font-size:1.03rem}
.hero .chips{margin-top:.85rem;display:flex;gap:.4rem;flex-wrap:wrap}
.hero .chips span{font-size:.8rem;background:rgba(255,255,255,.13);border:1px solid rgba(255,255,255,.24);
  border-radius:999px;padding:.14rem .65rem;color:#fff}
.passos{display:grid;grid-template-columns:repeat(5,1fr);gap:.7rem;margin:.6rem 0 1rem}
.passos .passo{border:1px solid rgba(128,128,128,.25);border-radius:14px;padding:.85rem .9rem;background:rgba(128,128,128,.05)}
.passos .n{width:1.7rem;height:1.7rem;border-radius:50%;background:#5B48A8;color:#fff;font-weight:700;
  display:flex;align-items:center;justify-content:center;font-size:.9rem;margin-bottom:.45rem}
.passos .t{font-weight:700;margin-bottom:.15rem}
.passos .d{font-size:.86rem;opacity:.8;line-height:1.35}
.faixa{display:grid;grid-template-columns:repeat(4,1fr);gap:.7rem;margin:.3rem 0 1rem}
.faixa .item{border-radius:12px;padding:.7rem .9rem;background:rgba(91,72,168,.09);border:1px solid rgba(91,72,168,.22)}
.faixa .rotulo{font-size:.78rem;opacity:.8}
.faixa .valor{font-size:1.2rem;font-weight:700;letter-spacing:-.01em}
.faixa.uma{grid-template-columns:1fr;margin:.25rem 0 .6rem}
.faixa .valor.menor{font-size:1.02rem}
.podio{display:grid;grid-template-columns:repeat(3,1fr);gap:.8rem;margin:.3rem 0 1rem}
.podio .cartao{border-radius:14px;padding:1rem 1.1rem;border:1px solid rgba(128,128,128,.28);background:rgba(128,128,128,.06)}
.podio .cartao.primeiro{background:linear-gradient(135deg,rgba(91,72,168,.20),rgba(30,140,132,.20));border-color:rgba(91,72,168,.6)}
.podio .posicao{font-size:.74rem;letter-spacing:.07em;text-transform:uppercase;opacity:.75;font-weight:600}
.podio .nome{font-size:1.12rem;font-weight:700;margin:.2rem 0 .1rem}
.podio .total{font-size:1.5rem;font-weight:800;letter-spacing:-.02em;margin-bottom:.25rem}
.podio .detalhe{font-size:.86rem;opacity:.88;line-height:1.45}
[data-testid="stMetricValue"]{font-size:1.9rem;font-weight:700;letter-spacing:-.02em}
[data-testid="stExpander"] details{border-radius:12px}
[data-testid="stMainBlockContainer"] hr{margin:.35rem 0 .6rem}
[data-testid="stVerticalBlockBorderWrapper"]{border-radius:14px}
.stButton>button,.stDownloadButton>button{border-radius:10px;font-weight:600}
button[kind="primary"],[data-testid="stBaseButton-primary"]{background:#5B48A8!important;border-color:#5B48A8!important;color:#fff!important}
button[kind="primary"]:hover,[data-testid="stBaseButton-primary"]:hover{background:#4A3A8F!important;border-color:#4A3A8F!important}
[data-testid="stRadio"]>div[role="radiogroup"]{gap:.5rem 1.2rem;flex-wrap:wrap}
.st-key-tela [data-testid="stWidgetLabel"]{display:none}
.st-key-tela [role="radiogroup"]{gap:.5rem!important;flex-wrap:wrap}
.st-key-tela label[data-testid="stRadioOption"],.st-key-tela label[data-baseweb="radio"]{border:1px solid rgba(91,72,168,.4);
  border-radius:999px;padding:.42rem 1rem;margin:0;background:rgba(91,72,168,.07);cursor:pointer;transition:background .15s,border-color .15s}
.st-key-tela label[data-testid="stRadioOption"]:hover,.st-key-tela label[data-baseweb="radio"]:hover{background:rgba(91,72,168,.16)}
.st-key-tela label[data-testid="stRadioOption"]>div>div:not([data-testid="stMarkdownContainer"]),
.st-key-tela label[data-baseweb="radio"]>div:first-child{display:none}
.st-key-tela label:has(input:checked){background:#5B48A8!important;border-color:#5B48A8!important}
.st-key-tela label:has(input:checked) p{color:#fff!important;font-weight:600}
@media(max-width:820px){.passos{grid-template-columns:repeat(2,1fr)}.faixa{grid-template-columns:repeat(2,1fr)}}
@media(max-width:650px){
  .block-container{padding:3.6rem .9rem 2rem}
  .hero{padding:1.2rem 1.1rem}.hero .titulo{font-size:1.75rem}
  .podio{grid-template-columns:1fr}
  [data-testid="stMetricValue"]{font-size:1.6rem!important}
  [data-testid="stHorizontalBlock"]{flex-wrap:wrap}
  [data-testid="stHorizontalBlock"]>[data-testid="stColumn"]{width:100%;min-width:100%;flex:1 1 100%}
}</style>"""
CABECALHO = """<div class="hero"><div class="selo">Simulador de financiamento · versão 7.0</div>
<div class="titulo">Construtora × Bancos</div>
<div class="sub">Compare o custo completo de continuar na construtora ou levar o saldo para qualquer banco, e planeje cada parcela.</div>
<div class="chips"><span>Caixa MCMV Faixa 4</span><span>Caixa SBPE</span><span>Banco do Brasil</span><span>BRB</span>
<span>Santander</span><span>Itaú</span><span>Bradesco</span><span>Inter</span><span>Sicoob</span><span>Poupex</span><span>Sicredi</span></div></div>"""
PASSOS = """<div class="passos">
<div class="passo"><div class="n">1</div><div class="t">Meu contrato</div><div class="d">Preço, entrada, mensais, reforços, chaves, datas e índices.</div></div>
<div class="passo"><div class="n">2</div><div class="t">Comparar bancos</div><div class="d">Ranking da construtora contra todos os bancos, com alertas.</div></div>
<div class="passo"><div class="n">3</div><div class="t">Detalhar um banco</div><div class="d">Construtora × o banco que você escolher, lado a lado.</div></div>
<div class="passo"><div class="n">4</div><div class="t">Parcelas futuras</div><div class="d">Tabela e gráfico de cada mês, com a composição da parcela.</div></div>
<div class="passo"><div class="n">5</div><div class="t">Quando transferir</div><div class="d">O estudo testa todos os meses de repasse.</div></div>
</div>"""


COR_DESTAQUE = "#5B48A8"


def aplicar_cor_de_destaque():
    """Troca o vermelho padrão do Streamlit pelo roxo do aplicativo, sem config.toml.

    Só age quando nenhuma cor foi configurada por você. Usa uma função interna do
    Streamlit; se ela mudar em versões futuras, o aplicativo segue com a cor padrão.
    """
    try:
        from streamlit import config as _config
        if _config.get_option("theme.primaryColor") is not None:
            return
        _config.set_option("theme.primaryColor", COR_DESTAQUE)
    except Exception:
        return
    st.rerun()


def main():
    st.set_page_config(page_title="Construtora × Bancos", page_icon="🏡", layout="wide")
    aplicar_cor_de_destaque()
    st.markdown(ESTILO, unsafe_allow_html=True)
    # Controles simples persistem ao mudar de página. Os editores usam suas
    # cópias de dados, pois seu estado interno é somente leitura no Streamlit.
    for chave in list(st.session_state):
        if chave in CAMPOS:
            st.session_state[chave] = st.session_state[chave]
    if "proxima_tela" in st.session_state:
        st.session_state["tela"] = st.session_state.pop("proxima_tela")
    st.markdown(CABECALHO, unsafe_allow_html=True)
    a, b = st.columns(2)
    a.button("Carregar dados de Wallace", key="exemplo", on_click=carregar_exemplo, type="primary", width="stretch")
    b.button("Novo contrato com padrões", key="novo", on_click=novo_contrato, width="stretch")
    if st.session_state.get("erro_importacao"):
        st.error(st.session_state.pop("erro_importacao"))
    if st.session_state.get("aviso_importacao"):
        st.info(st.session_state.pop("aviso_importacao"))
    if not st.session_state.get("perfil"):
        st.subheader("Seu contrato, com uma estimativa simples")
        st.write("Informe preço, entrada, mensais, semestrais, anuais e chaves. As taxas e a forma de operar de cada banco, os seguros e as médias de INCC, IPCA e TR já vêm preenchidos e podem ser ajustados.")
        st.markdown(PASSOS, unsafe_allow_html=True)
        st.caption(f"Para contratos com 100 parcelas pós-chaves e juros simples. Taxas dos bancos pesquisadas em {TAXAS_BANCOS_PESQUISA}; "
                   f"índices do Banco Central incorporados até {HISTORICO_BCB_ULTIMO['IPCA']}. Baixe os resultados em Excel ou CSV.")
        reabrir_configuracao()
        return
    st.caption(f"Dados em uso: {st.session_state['perfil']} · Construtora em 100 parcelas pós-chaves · Valores estimados, não propostas")
    tela = st.radio("O que você quer fazer?", TELAS, horizontal=True, key="tela", on_change=ao_navegar, label_visibility="collapsed")
    st.session_state["tela_anterior"] = tela
    st.divider()
    if tela == TELAS[0]:
        tela_dados()
        return
    r = st.session_state.get("resultado")
    if r is None:
        st.info("Preencha seu contrato e clique em Calcular para ver a comparação atualizada.")
        if st.button("Ir para Meu contrato", key="ir_dados", type="primary"):
            navegar(TELAS[0])
        return
    if tela == TELAS[1]:
        tela_multibancos(r)
    elif tela == TELAS[2]:
        tela_detalhe(r)
    elif tela == TELAS[3]:
        tela_parcelas(r)
    else:
        tela_estudo(r)


if __name__ == "__main__":
    main()
