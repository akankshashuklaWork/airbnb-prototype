/*
   Licensed to the Apache Software Foundation (ASF) under one or more
   contributor license agreements.  See the NOTICE file distributed with
   this work for additional information regarding copyright ownership.
   The ASF licenses this file to You under the Apache License, Version 2.0
   (the "License"); you may not use this file except in compliance with
   the License.  You may obtain a copy of the License at

       http://www.apache.org/licenses/LICENSE-2.0

   Unless required by applicable law or agreed to in writing, software
   distributed under the License is distributed on an "AS IS" BASIS,
   WITHOUT WARRANTIES OR CONDITIONS OF ANY KIND, either express or implied.
   See the License for the specific language governing permissions and
   limitations under the License.
*/
$(document).ready(function() {

    $(".click-title").mouseenter( function(    e){
        e.preventDefault();
        this.style.cursor="pointer";
    });
    $(".click-title").mousedown( function(event){
        event.preventDefault();
    });

    // Ugly code while this script is shared among several pages
    try{
        refreshHitsPerSecond(true);
    } catch(e){}
    try{
        refreshResponseTimeOverTime(true);
    } catch(e){}
    try{
        refreshResponseTimePercentiles();
    } catch(e){}
});


var responseTimePercentilesInfos = {
        data: {"result": {"minY": 2413.0, "minX": 0.0, "maxY": 22270.0, "series": [{"data": [[0.0, 2413.0], [0.1, 2606.0], [0.2, 2611.0], [0.3, 3706.0], [0.4, 3710.0], [0.5, 3754.0], [0.6, 4264.0], [0.7, 4503.0], [0.8, 4839.0], [0.9, 5230.0], [1.0, 5563.0], [1.1, 5697.0], [1.2, 5807.0], [1.3, 6034.0], [1.4, 6128.0], [1.5, 6352.0], [1.6, 6458.0], [1.7, 6755.0], [1.8, 7184.0], [1.9, 7397.0], [2.0, 7948.0], [2.1, 8063.0], [2.2, 8168.0], [2.3, 8187.0], [2.4, 8205.0], [2.5, 8394.0], [2.6, 9090.0], [2.7, 9540.0], [2.8, 9588.0], [2.9, 9670.0], [3.0, 9898.0], [3.1, 9997.0], [3.2, 10589.0], [3.3, 10590.0], [3.4, 10718.0], [3.5, 10842.0], [3.6, 11261.0], [3.7, 11372.0], [3.8, 11436.0], [3.9, 11704.0], [4.0, 11747.0], [4.1, 11754.0], [4.2, 12356.0], [4.3, 12873.0], [4.4, 12905.0], [4.5, 12910.0], [4.6, 13046.0], [4.7, 13113.0], [4.8, 13123.0], [4.9, 13203.0], [5.0, 13402.0], [5.1, 13807.0], [5.2, 13897.0], [5.3, 14045.0], [5.4, 14091.0], [5.5, 14098.0], [5.6, 14155.0], [5.7, 14237.0], [5.8, 14244.0], [5.9, 14253.0], [6.0, 14259.0], [6.1, 14293.0], [6.2, 14325.0], [6.3, 14349.0], [6.4, 14387.0], [6.5, 14399.0], [6.6, 14409.0], [6.7, 14412.0], [6.8, 14540.0], [6.9, 14553.0], [7.0, 14580.0], [7.1, 14605.0], [7.2, 14608.0], [7.3, 14641.0], [7.4, 14669.0], [7.5, 14670.0], [7.6, 14695.0], [7.7, 14720.0], [7.8, 14728.0], [7.9, 14747.0], [8.0, 14768.0], [8.1, 14792.0], [8.2, 14812.0], [8.3, 14822.0], [8.4, 14852.0], [8.5, 14881.0], [8.6, 14895.0], [8.7, 14921.0], [8.8, 14938.0], [8.9, 14951.0], [9.0, 14962.0], [9.1, 14970.0], [9.2, 14979.0], [9.3, 14983.0], [9.4, 15002.0], [9.5, 15011.0], [9.6, 15013.0], [9.7, 15014.0], [9.8, 15014.0], [9.9, 15017.0], [10.0, 15022.0], [10.1, 15026.0], [10.2, 15034.0], [10.3, 15034.0], [10.4, 15046.0], [10.5, 15061.0], [10.6, 15071.0], [10.7, 15078.0], [10.8, 15085.0], [10.9, 15085.0], [11.0, 15109.0], [11.1, 15120.0], [11.2, 15131.0], [11.3, 15134.0], [11.4, 15143.0], [11.5, 15153.0], [11.6, 15157.0], [11.7, 15173.0], [11.8, 15180.0], [11.9, 15189.0], [12.0, 15198.0], [12.1, 15212.0], [12.2, 15227.0], [12.3, 15228.0], [12.4, 15243.0], [12.5, 15254.0], [12.6, 15254.0], [12.7, 15256.0], [12.8, 15261.0], [12.9, 15265.0], [13.0, 15269.0], [13.1, 15287.0], [13.2, 15288.0], [13.3, 15292.0], [13.4, 15312.0], [13.5, 15316.0], [13.6, 15317.0], [13.7, 15319.0], [13.8, 15320.0], [13.9, 15326.0], [14.0, 15331.0], [14.1, 15335.0], [14.2, 15344.0], [14.3, 15347.0], [14.4, 15372.0], [14.5, 15379.0], [14.6, 15399.0], [14.7, 15402.0], [14.8, 15409.0], [14.9, 15411.0], [15.0, 15417.0], [15.1, 15424.0], [15.2, 15440.0], [15.3, 15449.0], [15.4, 15458.0], [15.5, 15464.0], [15.6, 15476.0], [15.7, 15476.0], [15.8, 15499.0], [15.9, 15506.0], [16.0, 15515.0], [16.1, 15520.0], [16.2, 15531.0], [16.3, 15546.0], [16.4, 15551.0], [16.5, 15554.0], [16.6, 15562.0], [16.7, 15562.0], [16.8, 15564.0], [16.9, 15567.0], [17.0, 15569.0], [17.1, 15573.0], [17.2, 15574.0], [17.3, 15586.0], [17.4, 15587.0], [17.5, 15594.0], [17.6, 15603.0], [17.7, 15604.0], [17.8, 15612.0], [17.9, 15624.0], [18.0, 15635.0], [18.1, 15635.0], [18.2, 15637.0], [18.3, 15645.0], [18.4, 15649.0], [18.5, 15658.0], [18.6, 15660.0], [18.7, 15664.0], [18.8, 15666.0], [18.9, 15687.0], [19.0, 15702.0], [19.1, 15706.0], [19.2, 15718.0], [19.3, 15729.0], [19.4, 15739.0], [19.5, 15744.0], [19.6, 15745.0], [19.7, 15748.0], [19.8, 15750.0], [19.9, 15757.0], [20.0, 15762.0], [20.1, 15766.0], [20.2, 15775.0], [20.3, 15779.0], [20.4, 15780.0], [20.5, 15780.0], [20.6, 15783.0], [20.7, 15808.0], [20.8, 15813.0], [20.9, 15819.0], [21.0, 15823.0], [21.1, 15824.0], [21.2, 15836.0], [21.3, 15848.0], [21.4, 15863.0], [21.5, 15863.0], [21.6, 15874.0], [21.7, 15898.0], [21.8, 15901.0], [21.9, 15908.0], [22.0, 15912.0], [22.1, 15927.0], [22.2, 15930.0], [22.3, 15945.0], [22.4, 15948.0], [22.5, 15954.0], [22.6, 15970.0], [22.7, 15981.0], [22.8, 15982.0], [22.9, 16010.0], [23.0, 16018.0], [23.1, 16019.0], [23.2, 16019.0], [23.3, 16023.0], [23.4, 16032.0], [23.5, 16034.0], [23.6, 16043.0], [23.7, 16050.0], [23.8, 16055.0], [23.9, 16056.0], [24.0, 16059.0], [24.1, 16062.0], [24.2, 16066.0], [24.3, 16070.0], [24.4, 16071.0], [24.5, 16072.0], [24.6, 16076.0], [24.7, 16086.0], [24.8, 16089.0], [24.9, 16092.0], [25.0, 16095.0], [25.1, 16101.0], [25.2, 16102.0], [25.3, 16105.0], [25.4, 16107.0], [25.5, 16118.0], [25.6, 16121.0], [25.7, 16131.0], [25.8, 16134.0], [25.9, 16135.0], [26.0, 16146.0], [26.1, 16147.0], [26.2, 16148.0], [26.3, 16153.0], [26.4, 16154.0], [26.5, 16164.0], [26.6, 16167.0], [26.7, 16168.0], [26.8, 16169.0], [26.9, 16170.0], [27.0, 16181.0], [27.1, 16192.0], [27.2, 16199.0], [27.3, 16199.0], [27.4, 16208.0], [27.5, 16212.0], [27.6, 16213.0], [27.7, 16216.0], [27.8, 16222.0], [27.9, 16223.0], [28.0, 16230.0], [28.1, 16230.0], [28.2, 16231.0], [28.3, 16232.0], [28.4, 16237.0], [28.5, 16240.0], [28.6, 16242.0], [28.7, 16248.0], [28.8, 16251.0], [28.9, 16255.0], [29.0, 16262.0], [29.1, 16267.0], [29.2, 16278.0], [29.3, 16278.0], [29.4, 16288.0], [29.5, 16296.0], [29.6, 16297.0], [29.7, 16305.0], [29.8, 16326.0], [29.9, 16333.0], [30.0, 16336.0], [30.1, 16343.0], [30.2, 16348.0], [30.3, 16349.0], [30.4, 16352.0], [30.5, 16355.0], [30.6, 16367.0], [30.7, 16367.0], [30.8, 16371.0], [30.9, 16379.0], [31.0, 16379.0], [31.1, 16380.0], [31.2, 16384.0], [31.3, 16388.0], [31.4, 16401.0], [31.5, 16410.0], [31.6, 16412.0], [31.7, 16413.0], [31.8, 16420.0], [31.9, 16425.0], [32.0, 16427.0], [32.1, 16443.0], [32.2, 16447.0], [32.3, 16449.0], [32.4, 16450.0], [32.5, 16452.0], [32.6, 16454.0], [32.7, 16456.0], [32.8, 16464.0], [32.9, 16469.0], [33.0, 16475.0], [33.1, 16479.0], [33.2, 16489.0], [33.3, 16492.0], [33.4, 16494.0], [33.5, 16504.0], [33.6, 16505.0], [33.7, 16505.0], [33.8, 16507.0], [33.9, 16513.0], [34.0, 16515.0], [34.1, 16516.0], [34.2, 16517.0], [34.3, 16518.0], [34.4, 16519.0], [34.5, 16524.0], [34.6, 16531.0], [34.7, 16532.0], [34.8, 16538.0], [34.9, 16549.0], [35.0, 16553.0], [35.1, 16554.0], [35.2, 16554.0], [35.3, 16561.0], [35.4, 16561.0], [35.5, 16562.0], [35.6, 16568.0], [35.7, 16576.0], [35.8, 16577.0], [35.9, 16581.0], [36.0, 16583.0], [36.1, 16587.0], [36.2, 16595.0], [36.3, 16600.0], [36.4, 16604.0], [36.5, 16606.0], [36.6, 16609.0], [36.7, 16611.0], [36.8, 16615.0], [36.9, 16622.0], [37.0, 16623.0], [37.1, 16625.0], [37.2, 16633.0], [37.3, 16639.0], [37.4, 16645.0], [37.5, 16646.0], [37.6, 16648.0], [37.7, 16650.0], [37.8, 16651.0], [37.9, 16660.0], [38.0, 16663.0], [38.1, 16664.0], [38.2, 16664.0], [38.3, 16667.0], [38.4, 16669.0], [38.5, 16669.0], [38.6, 16676.0], [38.7, 16679.0], [38.8, 16679.0], [38.9, 16679.0], [39.0, 16683.0], [39.1, 16697.0], [39.2, 16700.0], [39.3, 16703.0], [39.4, 16707.0], [39.5, 16710.0], [39.6, 16712.0], [39.7, 16716.0], [39.8, 16719.0], [39.9, 16724.0], [40.0, 16725.0], [40.1, 16729.0], [40.2, 16729.0], [40.3, 16734.0], [40.4, 16735.0], [40.5, 16738.0], [40.6, 16743.0], [40.7, 16744.0], [40.8, 16747.0], [40.9, 16748.0], [41.0, 16751.0], [41.1, 16753.0], [41.2, 16753.0], [41.3, 16757.0], [41.4, 16761.0], [41.5, 16768.0], [41.6, 16775.0], [41.7, 16779.0], [41.8, 16784.0], [41.9, 16785.0], [42.0, 16788.0], [42.1, 16796.0], [42.2, 16797.0], [42.3, 16800.0], [42.4, 16803.0], [42.5, 16806.0], [42.6, 16807.0], [42.7, 16815.0], [42.8, 16820.0], [42.9, 16824.0], [43.0, 16827.0], [43.1, 16829.0], [43.2, 16831.0], [43.3, 16832.0], [43.4, 16833.0], [43.5, 16840.0], [43.6, 16845.0], [43.7, 16848.0], [43.8, 16849.0], [43.9, 16852.0], [44.0, 16859.0], [44.1, 16865.0], [44.2, 16867.0], [44.3, 16870.0], [44.4, 16881.0], [44.5, 16888.0], [44.6, 16889.0], [44.7, 16894.0], [44.8, 16898.0], [44.9, 16899.0], [45.0, 16903.0], [45.1, 16907.0], [45.2, 16913.0], [45.3, 16918.0], [45.4, 16920.0], [45.5, 16927.0], [45.6, 16928.0], [45.7, 16931.0], [45.8, 16934.0], [45.9, 16939.0], [46.0, 16941.0], [46.1, 16944.0], [46.2, 16946.0], [46.3, 16948.0], [46.4, 16961.0], [46.5, 16965.0], [46.6, 16965.0], [46.7, 16970.0], [46.8, 16976.0], [46.9, 16977.0], [47.0, 16980.0], [47.1, 16982.0], [47.2, 16990.0], [47.3, 16991.0], [47.4, 16993.0], [47.5, 16997.0], [47.6, 16998.0], [47.7, 16999.0], [47.8, 17004.0], [47.9, 17005.0], [48.0, 17006.0], [48.1, 17007.0], [48.2, 17010.0], [48.3, 17017.0], [48.4, 17018.0], [48.5, 17037.0], [48.6, 17042.0], [48.7, 17046.0], [48.8, 17065.0], [48.9, 17067.0], [49.0, 17071.0], [49.1, 17076.0], [49.2, 17079.0], [49.3, 17086.0], [49.4, 17087.0], [49.5, 17091.0], [49.6, 17093.0], [49.7, 17095.0], [49.8, 17101.0], [49.9, 17110.0], [50.0, 17112.0], [50.1, 17116.0], [50.2, 17116.0], [50.3, 17118.0], [50.4, 17120.0], [50.5, 17124.0], [50.6, 17127.0], [50.7, 17129.0], [50.8, 17133.0], [50.9, 17144.0], [51.0, 17147.0], [51.1, 17153.0], [51.2, 17156.0], [51.3, 17158.0], [51.4, 17162.0], [51.5, 17164.0], [51.6, 17167.0], [51.7, 17171.0], [51.8, 17185.0], [51.9, 17187.0], [52.0, 17189.0], [52.1, 17189.0], [52.2, 17196.0], [52.3, 17199.0], [52.4, 17200.0], [52.5, 17203.0], [52.6, 17209.0], [52.7, 17215.0], [52.8, 17215.0], [52.9, 17221.0], [53.0, 17224.0], [53.1, 17229.0], [53.2, 17244.0], [53.3, 17244.0], [53.4, 17250.0], [53.5, 17254.0], [53.6, 17256.0], [53.7, 17265.0], [53.8, 17268.0], [53.9, 17273.0], [54.0, 17279.0], [54.1, 17279.0], [54.2, 17285.0], [54.3, 17287.0], [54.4, 17291.0], [54.5, 17292.0], [54.6, 17293.0], [54.7, 17303.0], [54.8, 17303.0], [54.9, 17305.0], [55.0, 17312.0], [55.1, 17320.0], [55.2, 17323.0], [55.3, 17324.0], [55.4, 17337.0], [55.5, 17344.0], [55.6, 17354.0], [55.7, 17358.0], [55.8, 17359.0], [55.9, 17362.0], [56.0, 17365.0], [56.1, 17377.0], [56.2, 17382.0], [56.3, 17394.0], [56.4, 17398.0], [56.5, 17400.0], [56.6, 17402.0], [56.7, 17411.0], [56.8, 17413.0], [56.9, 17417.0], [57.0, 17422.0], [57.1, 17425.0], [57.2, 17430.0], [57.3, 17435.0], [57.4, 17437.0], [57.5, 17443.0], [57.6, 17444.0], [57.7, 17450.0], [57.8, 17462.0], [57.9, 17464.0], [58.0, 17466.0], [58.1, 17474.0], [58.2, 17482.0], [58.3, 17482.0], [58.4, 17491.0], [58.5, 17499.0], [58.6, 17505.0], [58.7, 17515.0], [58.8, 17516.0], [58.9, 17517.0], [59.0, 17520.0], [59.1, 17527.0], [59.2, 17528.0], [59.3, 17532.0], [59.4, 17537.0], [59.5, 17541.0], [59.6, 17543.0], [59.7, 17546.0], [59.8, 17550.0], [59.9, 17554.0], [60.0, 17558.0], [60.1, 17562.0], [60.2, 17563.0], [60.3, 17577.0], [60.4, 17583.0], [60.5, 17588.0], [60.6, 17593.0], [60.7, 17594.0], [60.8, 17599.0], [60.9, 17601.0], [61.0, 17604.0], [61.1, 17609.0], [61.2, 17613.0], [61.3, 17614.0], [61.4, 17616.0], [61.5, 17619.0], [61.6, 17620.0], [61.7, 17623.0], [61.8, 17628.0], [61.9, 17631.0], [62.0, 17632.0], [62.1, 17642.0], [62.2, 17648.0], [62.3, 17648.0], [62.4, 17650.0], [62.5, 17659.0], [62.6, 17661.0], [62.7, 17663.0], [62.8, 17666.0], [62.9, 17667.0], [63.0, 17671.0], [63.1, 17671.0], [63.2, 17675.0], [63.3, 17676.0], [63.4, 17689.0], [63.5, 17700.0], [63.6, 17713.0], [63.7, 17714.0], [63.8, 17720.0], [63.9, 17723.0], [64.0, 17730.0], [64.1, 17733.0], [64.2, 17735.0], [64.3, 17736.0], [64.4, 17743.0], [64.5, 17746.0], [64.6, 17754.0], [64.7, 17755.0], [64.8, 17768.0], [64.9, 17771.0], [65.0, 17772.0], [65.1, 17777.0], [65.2, 17783.0], [65.3, 17785.0], [65.4, 17787.0], [65.5, 17788.0], [65.6, 17797.0], [65.7, 17799.0], [65.8, 17800.0], [65.9, 17803.0], [66.0, 17804.0], [66.1, 17806.0], [66.2, 17809.0], [66.3, 17811.0], [66.4, 17814.0], [66.5, 17815.0], [66.6, 17818.0], [66.7, 17819.0], [66.8, 17822.0], [66.9, 17824.0], [67.0, 17826.0], [67.1, 17828.0], [67.2, 17829.0], [67.3, 17833.0], [67.4, 17835.0], [67.5, 17837.0], [67.6, 17840.0], [67.7, 17844.0], [67.8, 17849.0], [67.9, 17850.0], [68.0, 17855.0], [68.1, 17856.0], [68.2, 17860.0], [68.3, 17861.0], [68.4, 17862.0], [68.5, 17870.0], [68.6, 17872.0], [68.7, 17874.0], [68.8, 17882.0], [68.9, 17885.0], [69.0, 17888.0], [69.1, 17888.0], [69.2, 17893.0], [69.3, 17895.0], [69.4, 17897.0], [69.5, 17901.0], [69.6, 17912.0], [69.7, 17915.0], [69.8, 17916.0], [69.9, 17917.0], [70.0, 17918.0], [70.1, 17920.0], [70.2, 17923.0], [70.3, 17925.0], [70.4, 17930.0], [70.5, 17930.0], [70.6, 17933.0], [70.7, 17936.0], [70.8, 17946.0], [70.9, 17948.0], [71.0, 17952.0], [71.1, 17953.0], [71.2, 17956.0], [71.3, 17957.0], [71.4, 17969.0], [71.5, 17969.0], [71.6, 17972.0], [71.7, 17974.0], [71.8, 17976.0], [71.9, 17978.0], [72.0, 17979.0], [72.1, 17981.0], [72.2, 17983.0], [72.3, 17986.0], [72.4, 17990.0], [72.5, 17995.0], [72.6, 17998.0], [72.7, 17999.0], [72.8, 18001.0], [72.9, 18006.0], [73.0, 18014.0], [73.1, 18019.0], [73.2, 18022.0], [73.3, 18029.0], [73.4, 18031.0], [73.5, 18031.0], [73.6, 18044.0], [73.7, 18050.0], [73.8, 18054.0], [73.9, 18058.0], [74.0, 18069.0], [74.1, 18077.0], [74.2, 18078.0], [74.3, 18093.0], [74.4, 18096.0], [74.5, 18100.0], [74.6, 18103.0], [74.7, 18104.0], [74.8, 18107.0], [74.9, 18109.0], [75.0, 18111.0], [75.1, 18113.0], [75.2, 18115.0], [75.3, 18125.0], [75.4, 18126.0], [75.5, 18127.0], [75.6, 18128.0], [75.7, 18130.0], [75.8, 18133.0], [75.9, 18135.0], [76.0, 18141.0], [76.1, 18146.0], [76.2, 18146.0], [76.3, 18148.0], [76.4, 18154.0], [76.5, 18161.0], [76.6, 18161.0], [76.7, 18173.0], [76.8, 18174.0], [76.9, 18174.0], [77.0, 18189.0], [77.1, 18198.0], [77.2, 18199.0], [77.3, 18206.0], [77.4, 18209.0], [77.5, 18212.0], [77.6, 18213.0], [77.7, 18216.0], [77.8, 18221.0], [77.9, 18222.0], [78.0, 18227.0], [78.1, 18234.0], [78.2, 18244.0], [78.3, 18244.0], [78.4, 18250.0], [78.5, 18257.0], [78.6, 18259.0], [78.7, 18264.0], [78.8, 18272.0], [78.9, 18281.0], [79.0, 18282.0], [79.1, 18287.0], [79.2, 18289.0], [79.3, 18291.0], [79.4, 18296.0], [79.5, 18299.0], [79.6, 18299.0], [79.7, 18306.0], [79.8, 18313.0], [79.9, 18314.0], [80.0, 18319.0], [80.1, 18329.0], [80.2, 18334.0], [80.3, 18335.0], [80.4, 18339.0], [80.5, 18344.0], [80.6, 18359.0], [80.7, 18360.0], [80.8, 18367.0], [80.9, 18369.0], [81.0, 18369.0], [81.1, 18377.0], [81.2, 18386.0], [81.3, 18389.0], [81.4, 18390.0], [81.5, 18394.0], [81.6, 18404.0], [81.7, 18406.0], [81.8, 18409.0], [81.9, 18415.0], [82.0, 18417.0], [82.1, 18419.0], [82.2, 18421.0], [82.3, 18432.0], [82.4, 18432.0], [82.5, 18452.0], [82.6, 18459.0], [82.7, 18468.0], [82.8, 18470.0], [82.9, 18475.0], [83.0, 18477.0], [83.1, 18495.0], [83.2, 18500.0], [83.3, 18512.0], [83.4, 18515.0], [83.5, 18526.0], [83.6, 18530.0], [83.7, 18536.0], [83.8, 18541.0], [83.9, 18546.0], [84.0, 18548.0], [84.1, 18548.0], [84.2, 18556.0], [84.3, 18561.0], [84.4, 18571.0], [84.5, 18580.0], [84.6, 18588.0], [84.7, 18591.0], [84.8, 18597.0], [84.9, 18603.0], [85.0, 18608.0], [85.1, 18613.0], [85.2, 18619.0], [85.3, 18638.0], [85.4, 18657.0], [85.5, 18670.0], [85.6, 18705.0], [85.7, 18711.0], [85.8, 18725.0], [85.9, 18735.0], [86.0, 18736.0], [86.1, 18741.0], [86.2, 18743.0], [86.3, 18759.0], [86.4, 18764.0], [86.5, 18771.0], [86.6, 18775.0], [86.7, 18781.0], [86.8, 18783.0], [86.9, 18797.0], [87.0, 18800.0], [87.1, 18815.0], [87.2, 18825.0], [87.3, 18831.0], [87.4, 18837.0], [87.5, 18857.0], [87.6, 18859.0], [87.7, 18862.0], [87.8, 18864.0], [87.9, 18866.0], [88.0, 18871.0], [88.1, 18882.0], [88.2, 18896.0], [88.3, 18919.0], [88.4, 18924.0], [88.5, 18930.0], [88.6, 18942.0], [88.7, 18962.0], [88.8, 18964.0], [88.9, 18985.0], [89.0, 18998.0], [89.1, 19005.0], [89.2, 19006.0], [89.3, 19021.0], [89.4, 19023.0], [89.5, 19036.0], [89.6, 19041.0], [89.7, 19053.0], [89.8, 19068.0], [89.9, 19095.0], [90.0, 19119.0], [90.1, 19140.0], [90.2, 19147.0], [90.3, 19152.0], [90.4, 19161.0], [90.5, 19171.0], [90.6, 19196.0], [90.7, 19201.0], [90.8, 19208.0], [90.9, 19217.0], [91.0, 19222.0], [91.1, 19227.0], [91.2, 19233.0], [91.3, 19239.0], [91.4, 19252.0], [91.5, 19289.0], [91.6, 19306.0], [91.7, 19309.0], [91.8, 19328.0], [91.9, 19331.0], [92.0, 19358.0], [92.1, 19371.0], [92.2, 19376.0], [92.3, 19386.0], [92.4, 19391.0], [92.5, 19406.0], [92.6, 19411.0], [92.7, 19426.0], [92.8, 19435.0], [92.9, 19437.0], [93.0, 19443.0], [93.1, 19446.0], [93.2, 19451.0], [93.3, 19456.0], [93.4, 19465.0], [93.5, 19499.0], [93.6, 19499.0], [93.7, 19503.0], [93.8, 19512.0], [93.9, 19513.0], [94.0, 19514.0], [94.1, 19543.0], [94.2, 19569.0], [94.3, 19575.0], [94.4, 19589.0], [94.5, 19600.0], [94.6, 19608.0], [94.7, 19640.0], [94.8, 19649.0], [94.9, 19650.0], [95.0, 19657.0], [95.1, 19674.0], [95.2, 19696.0], [95.3, 19699.0], [95.4, 19711.0], [95.5, 19719.0], [95.6, 19722.0], [95.7, 19764.0], [95.8, 19772.0], [95.9, 19812.0], [96.0, 19820.0], [96.1, 19870.0], [96.2, 19881.0], [96.3, 19884.0], [96.4, 19916.0], [96.5, 19929.0], [96.6, 19931.0], [96.7, 20091.0], [96.8, 20100.0], [96.9, 20112.0], [97.0, 20113.0], [97.1, 20135.0], [97.2, 20229.0], [97.3, 20258.0], [97.4, 20303.0], [97.5, 20349.0], [97.6, 20439.0], [97.7, 20440.0], [97.8, 20446.0], [97.9, 20461.0], [98.0, 20465.0], [98.1, 20487.0], [98.2, 20502.0], [98.3, 20504.0], [98.4, 20524.0], [98.5, 20538.0], [98.6, 20571.0], [98.7, 20578.0], [98.8, 20600.0], [98.9, 20623.0], [99.0, 20635.0], [99.1, 20736.0], [99.2, 20819.0], [99.3, 20886.0], [99.4, 20920.0], [99.5, 20937.0], [99.6, 20998.0], [99.7, 21062.0], [99.8, 21376.0], [99.9, 21391.0]], "isOverall": false, "label": "AI request completed", "isController": false}], "supportsControllersDiscrimination": true, "maxX": 100.0, "title": "Response Time Percentiles"}},
        getOptions: function() {
            return {
                series: {
                    points: { show: false }
                },
                legend: {
                    noColumns: 2,
                    show: true,
                    container: '#legendResponseTimePercentiles'
                },
                xaxis: {
                    tickDecimals: 1,
                    axisLabel: "Percentiles",
                    axisLabelUseCanvas: true,
                    axisLabelFontSizePixels: 12,
                    axisLabelFontFamily: 'Verdana, Arial',
                    axisLabelPadding: 20,
                },
                yaxis: {
                    axisLabel: "Percentile value in ms",
                    axisLabelUseCanvas: true,
                    axisLabelFontSizePixels: 12,
                    axisLabelFontFamily: 'Verdana, Arial',
                    axisLabelPadding: 20
                },
                grid: {
                    hoverable: true // IMPORTANT! this is needed for tooltip to
                                    // work
                },
                tooltip: true,
                tooltipOpts: {
                    content: "%s : %x.2 percentile was %y ms"
                },
                selection: { mode: "xy" },
            };
        },
        createGraph: function() {
            var data = this.data;
            var dataset = prepareData(data.result.series, $("#choicesResponseTimePercentiles"));
            var options = this.getOptions();
            prepareOptions(options, data);
            $.plot($("#flotResponseTimesPercentiles"), dataset, options);
            // setup overview
            $.plot($("#overviewResponseTimesPercentiles"), dataset, prepareOverviewOptions(options));
        }
};

/**
 * @param elementId Id of element where we display message
 */
function setEmptyGraph(elementId) {
    $(function() {
        $(elementId).text("No graph series with filter="+seriesFilter);
    });
}

// Response times percentiles
function refreshResponseTimePercentiles() {
    var infos = responseTimePercentilesInfos;
    prepareSeries(infos.data);
    if(infos.data.result.series.length == 0) {
        setEmptyGraph("#bodyResponseTimePercentiles");
        return;
    }
    if (isGraph($("#flotResponseTimesPercentiles"))){
        infos.createGraph();
    } else {
        var choiceContainer = $("#choicesResponseTimePercentiles");
        createLegend(choiceContainer, infos);
        infos.createGraph();
        setGraphZoomable("#flotResponseTimesPercentiles", "#overviewResponseTimesPercentiles");
        $('#bodyResponseTimePercentiles .legendColorBox > div').each(function(i){
            $(this).clone().prependTo(choiceContainer.find("li").eq(i));
        });
    }
}

var responseTimeDistributionInfos = {
        data: {"result": {"minY": 1.0, "minX": 2400.0, "maxY": 63.0, "series": [{"data": [[2400.0, 1.0], [2600.0, 4.0], [3700.0, 4.0], [3800.0, 1.0], [4200.0, 1.0], [4500.0, 1.0], [4800.0, 2.0], [5200.0, 3.0], [5500.0, 1.0], [5600.0, 1.0], [5700.0, 1.0], [5800.0, 1.0], [6100.0, 2.0], [6000.0, 1.0], [5900.0, 1.0], [6300.0, 2.0], [6500.0, 1.0], [6400.0, 1.0], [6700.0, 1.0], [7100.0, 1.0], [7300.0, 1.0], [7200.0, 1.0], [7900.0, 2.0], [8100.0, 4.0], [8000.0, 1.0], [8300.0, 1.0], [8200.0, 2.0], [8600.0, 1.0], [9200.0, 1.0], [9000.0, 1.0], [9500.0, 2.0], [9700.0, 1.0], [9600.0, 2.0], [9800.0, 1.0], [9900.0, 1.0], [10500.0, 4.0], [10700.0, 1.0], [10400.0, 1.0], [10900.0, 1.0], [10800.0, 1.0], [11200.0, 1.0], [11700.0, 4.0], [11400.0, 2.0], [11300.0, 2.0], [12300.0, 2.0], [12500.0, 1.0], [12800.0, 1.0], [13200.0, 1.0], [12900.0, 4.0], [13100.0, 3.0], [13000.0, 2.0], [13300.0, 1.0], [13400.0, 1.0], [13500.0, 1.0], [13800.0, 3.0], [14300.0, 6.0], [14200.0, 9.0], [14000.0, 4.0], [14100.0, 2.0], [14600.0, 9.0], [14700.0, 9.0], [14500.0, 5.0], [14400.0, 5.0], [14800.0, 8.0], [14900.0, 13.0], [15000.0, 26.0], [15200.0, 22.0], [15100.0, 19.0], [15300.0, 23.0], [15700.0, 28.0], [15400.0, 20.0], [15600.0, 24.0], [15500.0, 30.0], [15800.0, 19.0], [16100.0, 38.0], [16300.0, 29.0], [16200.0, 40.0], [16000.0, 38.0], [15900.0, 19.0], [16600.0, 49.0], [16700.0, 53.0], [17000.0, 35.0], [17100.0, 44.0], [16900.0, 47.0], [17300.0, 31.0], [17200.0, 39.0], [17400.0, 36.0], [16500.0, 48.0], [16400.0, 36.0], [16800.0, 46.0], [18300.0, 34.0], [17600.0, 45.0], [17500.0, 39.0], [17900.0, 56.0], [18100.0, 48.0], [18000.0, 29.0], [18400.0, 27.0], [18200.0, 40.0], [17800.0, 63.0], [17700.0, 39.0], [18600.0, 13.0], [19300.0, 15.0], [19400.0, 20.0], [19200.0, 15.0], [19100.0, 13.0], [18500.0, 28.0], [18700.0, 24.0], [18800.0, 21.0], [19000.0, 15.0], [18900.0, 14.0], [20300.0, 3.0], [19600.0, 15.0], [19700.0, 10.0], [19500.0, 14.0], [20200.0, 3.0], [19900.0, 5.0], [20100.0, 7.0], [20400.0, 11.0], [20000.0, 2.0], [19800.0, 8.0], [20500.0, 10.0], [20900.0, 5.0], [21300.0, 4.0], [20700.0, 2.0], [20800.0, 3.0], [20600.0, 5.0], [21000.0, 1.0], [22200.0, 1.0]], "isOverall": false, "label": "AI request completed", "isController": false}], "supportsControllersDiscrimination": true, "granularity": 100, "maxX": 22200.0, "title": "Response Time Distribution"}},
        getOptions: function() {
            var granularity = this.data.result.granularity;
            return {
                legend: {
                    noColumns: 2,
                    show: true,
                    container: '#legendResponseTimeDistribution'
                },
                xaxis:{
                    axisLabel: "Response times in ms",
                    axisLabelUseCanvas: true,
                    axisLabelFontSizePixels: 12,
                    axisLabelFontFamily: 'Verdana, Arial',
                    axisLabelPadding: 20,
                },
                yaxis: {
                    axisLabel: "Number of responses",
                    axisLabelUseCanvas: true,
                    axisLabelFontSizePixels: 12,
                    axisLabelFontFamily: 'Verdana, Arial',
                    axisLabelPadding: 20,
                },
                bars : {
                    show: true,
                    barWidth: this.data.result.granularity
                },
                grid: {
                    hoverable: true // IMPORTANT! this is needed for tooltip to
                                    // work
                },
                tooltip: true,
                tooltipOpts: {
                    content: function(label, xval, yval, flotItem){
                        return yval + " responses for " + label + " were between " + xval + " and " + (xval + granularity) + " ms";
                    }
                }
            };
        },
        createGraph: function() {
            var data = this.data;
            var options = this.getOptions();
            prepareOptions(options, data);
            $.plot($("#flotResponseTimeDistribution"), prepareData(data.result.series, $("#choicesResponseTimeDistribution")), options);
        }

};

// Response time distribution
function refreshResponseTimeDistribution() {
    var infos = responseTimeDistributionInfos;
    prepareSeries(infos.data);
    if(infos.data.result.series.length == 0) {
        setEmptyGraph("#bodyResponseTimeDistribution");
        return;
    }
    if (isGraph($("#flotResponseTimeDistribution"))){
        infos.createGraph();
    }else{
        var choiceContainer = $("#choicesResponseTimeDistribution");
        createLegend(choiceContainer, infos);
        infos.createGraph();
        $('#footerResponseTimeDistribution .legendColorBox > div').each(function(i){
            $(this).clone().prependTo(choiceContainer.find("li").eq(i));
        });
    }
};


var syntheticResponseTimeDistributionInfos = {
        data: {"result": {"minY": 292.0, "minX": 2.0, "ticks": [[0, "Requests having \nresponse time <= 500ms"], [1, "Requests having \nresponse time > 500ms and <= 1,500ms"], [2, "Requests having \nresponse time > 1,500ms"], [3, "Requests in error"]], "maxY": 1414.0, "series": [{"data": [], "color": "#9ACD32", "isOverall": false, "label": "Requests having \nresponse time <= 500ms", "isController": false}, {"data": [], "color": "yellow", "isOverall": false, "label": "Requests having \nresponse time > 500ms and <= 1,500ms", "isController": false}, {"data": [[2.0, 1414.0]], "color": "orange", "isOverall": false, "label": "Requests having \nresponse time > 1,500ms", "isController": false}, {"data": [[3.0, 292.0]], "color": "#FF6347", "isOverall": false, "label": "Requests in error", "isController": false}], "supportsControllersDiscrimination": false, "maxX": 3.0, "title": "Synthetic Response Times Distribution"}},
        getOptions: function() {
            return {
                legend: {
                    noColumns: 2,
                    show: true,
                    container: '#legendSyntheticResponseTimeDistribution'
                },
                xaxis:{
                    axisLabel: "Response times ranges",
                    axisLabelUseCanvas: true,
                    axisLabelFontSizePixels: 12,
                    axisLabelFontFamily: 'Verdana, Arial',
                    axisLabelPadding: 20,
                    tickLength:0,
                    min:-0.5,
                    max:3.5
                },
                yaxis: {
                    axisLabel: "Number of responses",
                    axisLabelUseCanvas: true,
                    axisLabelFontSizePixels: 12,
                    axisLabelFontFamily: 'Verdana, Arial',
                    axisLabelPadding: 20,
                },
                bars : {
                    show: true,
                    align: "center",
                    barWidth: 0.25,
                    fill:.75
                },
                grid: {
                    hoverable: true // IMPORTANT! this is needed for tooltip to
                                    // work
                },
                tooltip: true,
                tooltipOpts: {
                    content: function(label, xval, yval, flotItem){
                        return yval + " " + label;
                    }
                }
            };
        },
        createGraph: function() {
            var data = this.data;
            var options = this.getOptions();
            prepareOptions(options, data);
            options.xaxis.ticks = data.result.ticks;
            $.plot($("#flotSyntheticResponseTimeDistribution"), prepareData(data.result.series, $("#choicesSyntheticResponseTimeDistribution")), options);
        }

};

// Response time distribution
function refreshSyntheticResponseTimeDistribution() {
    var infos = syntheticResponseTimeDistributionInfos;
    prepareSeries(infos.data, true);
    if (isGraph($("#flotSyntheticResponseTimeDistribution"))){
        infos.createGraph();
    }else{
        var choiceContainer = $("#choicesSyntheticResponseTimeDistribution");
        createLegend(choiceContainer, infos);
        infos.createGraph();
        $('#footerSyntheticResponseTimeDistribution .legendColorBox > div').each(function(i){
            $(this).clone().prependTo(choiceContainer.find("li").eq(i));
        });
    }
};

var activeThreadsOverTimeInfos = {
        data: {"result": {"minY": 53.0, "minX": 1.79666724E12, "maxY": 100.0, "series": [{"data": [[1.79666736E12, 100.0], [1.79666754E12, 99.34470989761091], [1.79666724E12, 53.0], [1.79666742E12, 100.0], [1.7966673E12, 99.47633136094665], [1.79666748E12, 100.0]], "isOverall": false, "label": "Guests", "isController": false}], "supportsControllersDiscrimination": false, "granularity": 60000, "maxX": 1.79666754E12, "title": "Active Threads Over Time"}},
        getOptions: function() {
            return {
                series: {
                    stack: true,
                    lines: {
                        show: true,
                        fill: true
                    },
                    points: {
                        show: true
                    }
                },
                xaxis: {
                    mode: "time",
                    timeformat: getTimeFormat(this.data.result.granularity),
                    axisLabel: getElapsedTimeLabel(this.data.result.granularity),
                    axisLabelUseCanvas: true,
                    axisLabelFontSizePixels: 12,
                    axisLabelFontFamily: 'Verdana, Arial',
                    axisLabelPadding: 20,
                },
                yaxis: {
                    axisLabel: "Number of active threads",
                    axisLabelUseCanvas: true,
                    axisLabelFontSizePixels: 12,
                    axisLabelFontFamily: 'Verdana, Arial',
                    axisLabelPadding: 20
                },
                legend: {
                    noColumns: 6,
                    show: true,
                    container: '#legendActiveThreadsOverTime'
                },
                grid: {
                    hoverable: true // IMPORTANT! this is needed for tooltip to
                                    // work
                },
                selection: {
                    mode: 'xy'
                },
                tooltip: true,
                tooltipOpts: {
                    content: "%s : At %x there were %y active threads"
                }
            };
        },
        createGraph: function() {
            var data = this.data;
            var dataset = prepareData(data.result.series, $("#choicesActiveThreadsOverTime"));
            var options = this.getOptions();
            prepareOptions(options, data);
            $.plot($("#flotActiveThreadsOverTime"), dataset, options);
            // setup overview
            $.plot($("#overviewActiveThreadsOverTime"), dataset, prepareOverviewOptions(options));
        }
};

// Active Threads Over Time
function refreshActiveThreadsOverTime(fixTimestamps) {
    var infos = activeThreadsOverTimeInfos;
    prepareSeries(infos.data);
    if(fixTimestamps) {
        fixTimeStamps(infos.data.result.series, -28800000);
    }
    if(isGraph($("#flotActiveThreadsOverTime"))) {
        infos.createGraph();
    }else{
        var choiceContainer = $("#choicesActiveThreadsOverTime");
        createLegend(choiceContainer, infos);
        infos.createGraph();
        setGraphZoomable("#flotActiveThreadsOverTime", "#overviewActiveThreadsOverTime");
        $('#footerActiveThreadsOverTime .legendColorBox > div').each(function(i){
            $(this).clone().prependTo(choiceContainer.find("li").eq(i));
        });
    }
};

var timeVsThreadsInfos = {
        data: {"result": {"minY": 2561.5, "minX": 39.0, "maxY": 18394.0, "series": [{"data": [[39.0, 2561.5], [40.0, 2606.0], [50.0, 7907.75], [51.0, 3782.5], [62.0, 4503.0], [64.0, 4264.0], [65.0, 5097.0], [66.0, 5048.5], [75.0, 6171.0], [77.0, 5724.0], [78.0, 5563.0], [79.0, 12633.5], [76.0, 17822.0], [80.0, 12711.25], [82.0, 17849.0], [81.0, 17855.0], [86.0, 5807.0], [88.0, 18394.0], [94.0, 6488.75], [92.0, 18029.0], [97.0, 5990.0], [98.0, 7334.5], [99.0, 7184.0], [100.0, 17039.02282282283]], "isOverall": false, "label": "AI request completed", "isController": false}, {"data": [[99.3153575615476, 16822.56740914423]], "isOverall": false, "label": "AI request completed-Aggregated", "isController": false}], "supportsControllersDiscrimination": true, "maxX": 100.0, "title": "Time VS Threads"}},
        getOptions: function() {
            return {
                series: {
                    lines: {
                        show: true
                    },
                    points: {
                        show: true
                    }
                },
                xaxis: {
                    axisLabel: "Number of active threads",
                    axisLabelUseCanvas: true,
                    axisLabelFontSizePixels: 12,
                    axisLabelFontFamily: 'Verdana, Arial',
                    axisLabelPadding: 20,
                },
                yaxis: {
                    axisLabel: "Average response times in ms",
                    axisLabelUseCanvas: true,
                    axisLabelFontSizePixels: 12,
                    axisLabelFontFamily: 'Verdana, Arial',
                    axisLabelPadding: 20
                },
                legend: { noColumns: 2,show: true, container: '#legendTimeVsThreads' },
                selection: {
                    mode: 'xy'
                },
                grid: {
                    hoverable: true // IMPORTANT! this is needed for tooltip to work
                },
                tooltip: true,
                tooltipOpts: {
                    content: "%s: At %x.2 active threads, Average response time was %y.2 ms"
                }
            };
        },
        createGraph: function() {
            var data = this.data;
            var dataset = prepareData(data.result.series, $("#choicesTimeVsThreads"));
            var options = this.getOptions();
            prepareOptions(options, data);
            $.plot($("#flotTimesVsThreads"), dataset, options);
            // setup overview
            $.plot($("#overviewTimesVsThreads"), dataset, prepareOverviewOptions(options));
        }
};

// Time vs threads
function refreshTimeVsThreads(){
    var infos = timeVsThreadsInfos;
    prepareSeries(infos.data);
    if(infos.data.result.series.length == 0) {
        setEmptyGraph("#bodyTimeVsThreads");
        return;
    }
    if(isGraph($("#flotTimesVsThreads"))){
        infos.createGraph();
    }else{
        var choiceContainer = $("#choicesTimeVsThreads");
        createLegend(choiceContainer, infos);
        infos.createGraph();
        setGraphZoomable("#flotTimesVsThreads", "#overviewTimesVsThreads");
        $('#footerTimeVsThreads .legendColorBox > div').each(function(i){
            $(this).clone().prependTo(choiceContainer.find("li").eq(i));
        });
    }
};

var bytesThroughputOverTimeInfos = {
        data : {"result": {"minY": 0.0, "minX": 1.79666724E12, "maxY": 4.9E-324, "series": [{"data": [[1.79666736E12, 0.0], [1.79666754E12, 0.0], [1.79666724E12, 0.0], [1.79666742E12, 0.0], [1.7966673E12, 0.0], [1.79666748E12, 0.0]], "isOverall": false, "label": "Bytes received per second", "isController": false}, {"data": [[1.79666736E12, 0.0], [1.79666754E12, 0.0], [1.79666724E12, 0.0], [1.79666742E12, 0.0], [1.7966673E12, 0.0], [1.79666748E12, 0.0]], "isOverall": false, "label": "Bytes sent per second", "isController": false}], "supportsControllersDiscrimination": false, "granularity": 60000, "maxX": 1.79666754E12, "title": "Bytes Throughput Over Time"}},
        getOptions : function(){
            return {
                series: {
                    lines: {
                        show: true
                    },
                    points: {
                        show: true
                    }
                },
                xaxis: {
                    mode: "time",
                    timeformat: getTimeFormat(this.data.result.granularity),
                    axisLabel: getElapsedTimeLabel(this.data.result.granularity) ,
                    axisLabelUseCanvas: true,
                    axisLabelFontSizePixels: 12,
                    axisLabelFontFamily: 'Verdana, Arial',
                    axisLabelPadding: 20,
                },
                yaxis: {
                    axisLabel: "Bytes / sec",
                    axisLabelUseCanvas: true,
                    axisLabelFontSizePixels: 12,
                    axisLabelFontFamily: 'Verdana, Arial',
                    axisLabelPadding: 20,
                },
                legend: {
                    noColumns: 2,
                    show: true,
                    container: '#legendBytesThroughputOverTime'
                },
                selection: {
                    mode: "xy"
                },
                grid: {
                    hoverable: true // IMPORTANT! this is needed for tooltip to
                                    // work
                },
                tooltip: true,
                tooltipOpts: {
                    content: "%s at %x was %y"
                }
            };
        },
        createGraph : function() {
            var data = this.data;
            var dataset = prepareData(data.result.series, $("#choicesBytesThroughputOverTime"));
            var options = this.getOptions();
            prepareOptions(options, data);
            $.plot($("#flotBytesThroughputOverTime"), dataset, options);
            // setup overview
            $.plot($("#overviewBytesThroughputOverTime"), dataset, prepareOverviewOptions(options));
        }
};

// Bytes throughput Over Time
function refreshBytesThroughputOverTime(fixTimestamps) {
    var infos = bytesThroughputOverTimeInfos;
    prepareSeries(infos.data);
    if(fixTimestamps) {
        fixTimeStamps(infos.data.result.series, -28800000);
    }
    if(isGraph($("#flotBytesThroughputOverTime"))){
        infos.createGraph();
    }else{
        var choiceContainer = $("#choicesBytesThroughputOverTime");
        createLegend(choiceContainer, infos);
        infos.createGraph();
        setGraphZoomable("#flotBytesThroughputOverTime", "#overviewBytesThroughputOverTime");
        $('#footerBytesThroughputOverTime .legendColorBox > div').each(function(i){
            $(this).clone().prependTo(choiceContainer.find("li").eq(i));
        });
    }
}

var responseTimesOverTimeInfos = {
        data: {"result": {"minY": 3864.647058823529, "minX": 1.79666724E12, "maxY": 18120.52559726963, "series": [{"data": [[1.79666736E12, 16126.838356164386], [1.79666754E12, 18120.52559726963], [1.79666724E12, 3864.647058823529], [1.79666742E12, 16968.139275766025], [1.7966673E12, 15855.33136094675], [1.79666748E12, 17926.12874251496]], "isOverall": false, "label": "AI request completed", "isController": false}], "supportsControllersDiscrimination": true, "granularity": 60000, "maxX": 1.79666754E12, "title": "Response Time Over Time"}},
        getOptions: function(){
            return {
                series: {
                    lines: {
                        show: true
                    },
                    points: {
                        show: true
                    }
                },
                xaxis: {
                    mode: "time",
                    timeformat: getTimeFormat(this.data.result.granularity),
                    axisLabel: getElapsedTimeLabel(this.data.result.granularity),
                    axisLabelUseCanvas: true,
                    axisLabelFontSizePixels: 12,
                    axisLabelFontFamily: 'Verdana, Arial',
                    axisLabelPadding: 20,
                },
                yaxis: {
                    axisLabel: "Average response time in ms",
                    axisLabelUseCanvas: true,
                    axisLabelFontSizePixels: 12,
                    axisLabelFontFamily: 'Verdana, Arial',
                    axisLabelPadding: 20,
                },
                legend: {
                    noColumns: 2,
                    show: true,
                    container: '#legendResponseTimesOverTime'
                },
                selection: {
                    mode: 'xy'
                },
                grid: {
                    hoverable: true // IMPORTANT! this is needed for tooltip to
                                    // work
                },
                tooltip: true,
                tooltipOpts: {
                    content: "%s : at %x Average response time was %y ms"
                }
            };
        },
        createGraph: function() {
            var data = this.data;
            var dataset = prepareData(data.result.series, $("#choicesResponseTimesOverTime"));
            var options = this.getOptions();
            prepareOptions(options, data);
            $.plot($("#flotResponseTimesOverTime"), dataset, options);
            // setup overview
            $.plot($("#overviewResponseTimesOverTime"), dataset, prepareOverviewOptions(options));
        }
};

// Response Times Over Time
function refreshResponseTimeOverTime(fixTimestamps) {
    var infos = responseTimesOverTimeInfos;
    prepareSeries(infos.data);
    if(infos.data.result.series.length == 0) {
        setEmptyGraph("#bodyResponseTimeOverTime");
        return;
    }
    if(fixTimestamps) {
        fixTimeStamps(infos.data.result.series, -28800000);
    }
    if(isGraph($("#flotResponseTimesOverTime"))){
        infos.createGraph();
    }else{
        var choiceContainer = $("#choicesResponseTimesOverTime");
        createLegend(choiceContainer, infos);
        infos.createGraph();
        setGraphZoomable("#flotResponseTimesOverTime", "#overviewResponseTimesOverTime");
        $('#footerResponseTimesOverTime .legendColorBox > div').each(function(i){
            $(this).clone().prependTo(choiceContainer.find("li").eq(i));
        });
    }
};

var latenciesOverTimeInfos = {
        data: {"result": {"minY": 0.0, "minX": 1.79666724E12, "maxY": 4.9E-324, "series": [{"data": [[1.79666736E12, 0.0], [1.79666754E12, 0.0], [1.79666724E12, 0.0], [1.79666742E12, 0.0], [1.7966673E12, 0.0], [1.79666748E12, 0.0]], "isOverall": false, "label": "AI request completed", "isController": false}], "supportsControllersDiscrimination": true, "granularity": 60000, "maxX": 1.79666754E12, "title": "Latencies Over Time"}},
        getOptions: function() {
            return {
                series: {
                    lines: {
                        show: true
                    },
                    points: {
                        show: true
                    }
                },
                xaxis: {
                    mode: "time",
                    timeformat: getTimeFormat(this.data.result.granularity),
                    axisLabel: getElapsedTimeLabel(this.data.result.granularity),
                    axisLabelUseCanvas: true,
                    axisLabelFontSizePixels: 12,
                    axisLabelFontFamily: 'Verdana, Arial',
                    axisLabelPadding: 20,
                },
                yaxis: {
                    axisLabel: "Average response latencies in ms",
                    axisLabelUseCanvas: true,
                    axisLabelFontSizePixels: 12,
                    axisLabelFontFamily: 'Verdana, Arial',
                    axisLabelPadding: 20,
                },
                legend: {
                    noColumns: 2,
                    show: true,
                    container: '#legendLatenciesOverTime'
                },
                selection: {
                    mode: 'xy'
                },
                grid: {
                    hoverable: true // IMPORTANT! this is needed for tooltip to
                                    // work
                },
                tooltip: true,
                tooltipOpts: {
                    content: "%s : at %x Average latency was %y ms"
                }
            };
        },
        createGraph: function () {
            var data = this.data;
            var dataset = prepareData(data.result.series, $("#choicesLatenciesOverTime"));
            var options = this.getOptions();
            prepareOptions(options, data);
            $.plot($("#flotLatenciesOverTime"), dataset, options);
            // setup overview
            $.plot($("#overviewLatenciesOverTime"), dataset, prepareOverviewOptions(options));
        }
};

// Latencies Over Time
function refreshLatenciesOverTime(fixTimestamps) {
    var infos = latenciesOverTimeInfos;
    prepareSeries(infos.data);
    if(infos.data.result.series.length == 0) {
        setEmptyGraph("#bodyLatenciesOverTime");
        return;
    }
    if(fixTimestamps) {
        fixTimeStamps(infos.data.result.series, -28800000);
    }
    if(isGraph($("#flotLatenciesOverTime"))) {
        infos.createGraph();
    }else {
        var choiceContainer = $("#choicesLatenciesOverTime");
        createLegend(choiceContainer, infos);
        infos.createGraph();
        setGraphZoomable("#flotLatenciesOverTime", "#overviewLatenciesOverTime");
        $('#footerLatenciesOverTime .legendColorBox > div').each(function(i){
            $(this).clone().prependTo(choiceContainer.find("li").eq(i));
        });
    }
};

var connectTimeOverTimeInfos = {
        data: {"result": {"minY": 0.0, "minX": 1.79666724E12, "maxY": 4.9E-324, "series": [{"data": [[1.79666736E12, 0.0], [1.79666754E12, 0.0], [1.79666724E12, 0.0], [1.79666742E12, 0.0], [1.7966673E12, 0.0], [1.79666748E12, 0.0]], "isOverall": false, "label": "AI request completed", "isController": false}], "supportsControllersDiscrimination": true, "granularity": 60000, "maxX": 1.79666754E12, "title": "Connect Time Over Time"}},
        getOptions: function() {
            return {
                series: {
                    lines: {
                        show: true
                    },
                    points: {
                        show: true
                    }
                },
                xaxis: {
                    mode: "time",
                    timeformat: getTimeFormat(this.data.result.granularity),
                    axisLabel: getConnectTimeLabel(this.data.result.granularity),
                    axisLabelUseCanvas: true,
                    axisLabelFontSizePixels: 12,
                    axisLabelFontFamily: 'Verdana, Arial',
                    axisLabelPadding: 20,
                },
                yaxis: {
                    axisLabel: "Average Connect Time in ms",
                    axisLabelUseCanvas: true,
                    axisLabelFontSizePixels: 12,
                    axisLabelFontFamily: 'Verdana, Arial',
                    axisLabelPadding: 20,
                },
                legend: {
                    noColumns: 2,
                    show: true,
                    container: '#legendConnectTimeOverTime'
                },
                selection: {
                    mode: 'xy'
                },
                grid: {
                    hoverable: true // IMPORTANT! this is needed for tooltip to
                                    // work
                },
                tooltip: true,
                tooltipOpts: {
                    content: "%s : at %x Average connect time was %y ms"
                }
            };
        },
        createGraph: function () {
            var data = this.data;
            var dataset = prepareData(data.result.series, $("#choicesConnectTimeOverTime"));
            var options = this.getOptions();
            prepareOptions(options, data);
            $.plot($("#flotConnectTimeOverTime"), dataset, options);
            // setup overview
            $.plot($("#overviewConnectTimeOverTime"), dataset, prepareOverviewOptions(options));
        }
};

// Connect Time Over Time
function refreshConnectTimeOverTime(fixTimestamps) {
    var infos = connectTimeOverTimeInfos;
    prepareSeries(infos.data);
    if(infos.data.result.series.length == 0) {
        setEmptyGraph("#bodyConnectTimeOverTime");
        return;
    }
    if(fixTimestamps) {
        fixTimeStamps(infos.data.result.series, -28800000);
    }
    if(isGraph($("#flotConnectTimeOverTime"))) {
        infos.createGraph();
    }else {
        var choiceContainer = $("#choicesConnectTimeOverTime");
        createLegend(choiceContainer, infos);
        infos.createGraph();
        setGraphZoomable("#flotConnectTimeOverTime", "#overviewConnectTimeOverTime");
        $('#footerConnectTimeOverTime .legendColorBox > div').each(function(i){
            $(this).clone().prependTo(choiceContainer.find("li").eq(i));
        });
    }
};

var responseTimePercentilesOverTimeInfos = {
        data: {"result": {"minY": 2413.0, "minX": 1.79666724E12, "maxY": 22270.0, "series": [{"data": [[1.79666736E12, 18815.0], [1.79666754E12, 20635.0], [1.79666724E12, 5258.0], [1.79666742E12, 18868.0], [1.7966673E12, 22270.0], [1.79666748E12, 20303.0]], "isOverall": false, "label": "Max", "isController": false}, {"data": [[1.79666736E12, 14387.0], [1.79666754E12, 16420.0], [1.79666724E12, 2413.0], [1.79666742E12, 15227.0], [1.7966673E12, 5563.0], [1.79666748E12, 16639.0]], "isOverall": false, "label": "Min", "isController": false}, {"data": [[1.79666736E12, 17379.0], [1.79666754E12, 19870.5], [1.79666724E12, 5235.6], [1.79666742E12, 18004.0], [1.7966673E12, 20325.300000000003], [1.79666748E12, 19393.0]], "isOverall": false, "label": "90th percentile", "isController": false}, {"data": [[1.79666736E12, 18506.84], [1.79666754E12, 20627.92], [1.79666724E12, 5258.0], [1.79666742E12, 18501.27], [1.7966673E12, 21384.54], [1.79666748E12, 20234.51]], "isOverall": false, "label": "99th percentile", "isController": false}, {"data": [[1.79666736E12, 16066.0], [1.79666754E12, 18299.0], [1.79666724E12, 3754.0], [1.79666742E12, 16890.0], [1.7966673E12, 16100.5], [1.79666748E12, 18267.5]], "isOverall": false, "label": "Median", "isController": false}, {"data": [[1.79666736E12, 17835.0], [1.79666754E12, 20441.05], [1.79666724E12, 5258.0], [1.79666742E12, 18236.9], [1.7966673E12, 20647.65], [1.79666748E12, 19621.45]], "isOverall": false, "label": "95th percentile", "isController": false}], "supportsControllersDiscrimination": false, "granularity": 60000, "maxX": 1.79666754E12, "title": "Response Time Percentiles Over Time (successful requests only)"}},
        getOptions: function() {
            return {
                series: {
                    lines: {
                        show: true,
                        fill: true
                    },
                    points: {
                        show: true
                    }
                },
                xaxis: {
                    mode: "time",
                    timeformat: getTimeFormat(this.data.result.granularity),
                    axisLabel: getElapsedTimeLabel(this.data.result.granularity),
                    axisLabelUseCanvas: true,
                    axisLabelFontSizePixels: 12,
                    axisLabelFontFamily: 'Verdana, Arial',
                    axisLabelPadding: 20,
                },
                yaxis: {
                    axisLabel: "Response Time in ms",
                    axisLabelUseCanvas: true,
                    axisLabelFontSizePixels: 12,
                    axisLabelFontFamily: 'Verdana, Arial',
                    axisLabelPadding: 20,
                },
                legend: {
                    noColumns: 2,
                    show: true,
                    container: '#legendResponseTimePercentilesOverTime'
                },
                selection: {
                    mode: 'xy'
                },
                grid: {
                    hoverable: true // IMPORTANT! this is needed for tooltip to
                                    // work
                },
                tooltip: true,
                tooltipOpts: {
                    content: "%s : at %x Response time was %y ms"
                }
            };
        },
        createGraph: function () {
            var data = this.data;
            var dataset = prepareData(data.result.series, $("#choicesResponseTimePercentilesOverTime"));
            var options = this.getOptions();
            prepareOptions(options, data);
            $.plot($("#flotResponseTimePercentilesOverTime"), dataset, options);
            // setup overview
            $.plot($("#overviewResponseTimePercentilesOverTime"), dataset, prepareOverviewOptions(options));
        }
};

// Response Time Percentiles Over Time
function refreshResponseTimePercentilesOverTime(fixTimestamps) {
    var infos = responseTimePercentilesOverTimeInfos;
    prepareSeries(infos.data);
    if(fixTimestamps) {
        fixTimeStamps(infos.data.result.series, -28800000);
    }
    if(isGraph($("#flotResponseTimePercentilesOverTime"))) {
        infos.createGraph();
    }else {
        var choiceContainer = $("#choicesResponseTimePercentilesOverTime");
        createLegend(choiceContainer, infos);
        infos.createGraph();
        setGraphZoomable("#flotResponseTimePercentilesOverTime", "#overviewResponseTimePercentilesOverTime");
        $('#footerResponseTimePercentilesOverTime .legendColorBox > div').each(function(i){
            $(this).clone().prependTo(choiceContainer.find("li").eq(i));
        });
    }
};


var responseTimeVsRequestInfos = {
    data: {"result": {"minY": 14853.5, "minX": 1.0, "maxY": 18597.0, "series": [{"data": [[2.0, 16879.0], [8.0, 17205.0], [9.0, 16525.0], [10.0, 17244.0], [11.0, 16440.0], [12.0, 14853.5], [3.0, 17550.0], [13.0, 16742.0], [14.0, 18394.5], [1.0, 16771.5], [4.0, 18280.0], [16.0, 16983.0], [5.0, 16834.5], [6.0, 16965.0], [7.0, 17628.0]], "isOverall": false, "label": "Successes", "isController": false}, {"data": [[8.0, 16931.0], [2.0, 17723.5], [9.0, 17663.0], [10.0, 17435.0], [11.0, 17973.0], [3.0, 18597.0], [13.0, 16980.0], [14.0, 17130.5], [1.0, 17417.0], [4.0, 16777.0], [5.0, 17467.0], [6.0, 17593.0], [7.0, 17705.0]], "isOverall": false, "label": "Failures", "isController": false}], "supportsControllersDiscrimination": false, "granularity": 1000, "maxX": 16.0, "title": "Response Time Vs Request"}},
    getOptions: function() {
        return {
            series: {
                lines: {
                    show: false
                },
                points: {
                    show: true
                }
            },
            xaxis: {
                axisLabel: "Global number of requests per second",
                axisLabelUseCanvas: true,
                axisLabelFontSizePixels: 12,
                axisLabelFontFamily: 'Verdana, Arial',
                axisLabelPadding: 20,
            },
            yaxis: {
                axisLabel: "Median Response Time in ms",
                axisLabelUseCanvas: true,
                axisLabelFontSizePixels: 12,
                axisLabelFontFamily: 'Verdana, Arial',
                axisLabelPadding: 20,
            },
            legend: {
                noColumns: 2,
                show: true,
                container: '#legendResponseTimeVsRequest'
            },
            selection: {
                mode: 'xy'
            },
            grid: {
                hoverable: true // IMPORTANT! this is needed for tooltip to work
            },
            tooltip: true,
            tooltipOpts: {
                content: "%s : Median response time at %x req/s was %y ms"
            },
            colors: ["#9ACD32", "#FF6347"]
        };
    },
    createGraph: function () {
        var data = this.data;
        var dataset = prepareData(data.result.series, $("#choicesResponseTimeVsRequest"));
        var options = this.getOptions();
        prepareOptions(options, data);
        $.plot($("#flotResponseTimeVsRequest"), dataset, options);
        // setup overview
        $.plot($("#overviewResponseTimeVsRequest"), dataset, prepareOverviewOptions(options));

    }
};

// Response Time vs Request
function refreshResponseTimeVsRequest() {
    var infos = responseTimeVsRequestInfos;
    prepareSeries(infos.data);
    if (isGraph($("#flotResponseTimeVsRequest"))){
        infos.createGraph();
    }else{
        var choiceContainer = $("#choicesResponseTimeVsRequest");
        createLegend(choiceContainer, infos);
        infos.createGraph();
        setGraphZoomable("#flotResponseTimeVsRequest", "#overviewResponseTimeVsRequest");
        $('#footerResponseRimeVsRequest .legendColorBox > div').each(function(i){
            $(this).clone().prependTo(choiceContainer.find("li").eq(i));
        });
    }
};


var latenciesVsRequestInfos = {
    data: {"result": {"minY": 0.0, "minX": 1.0, "maxY": 4.9E-324, "series": [{"data": [[2.0, 0.0], [8.0, 0.0], [9.0, 0.0], [10.0, 0.0], [11.0, 0.0], [12.0, 0.0], [3.0, 0.0], [13.0, 0.0], [14.0, 0.0], [1.0, 0.0], [4.0, 0.0], [16.0, 0.0], [5.0, 0.0], [6.0, 0.0], [7.0, 0.0]], "isOverall": false, "label": "Successes", "isController": false}, {"data": [[8.0, 0.0], [2.0, 0.0], [9.0, 0.0], [10.0, 0.0], [11.0, 0.0], [3.0, 0.0], [13.0, 0.0], [14.0, 0.0], [1.0, 0.0], [4.0, 0.0], [5.0, 0.0], [6.0, 0.0], [7.0, 0.0]], "isOverall": false, "label": "Failures", "isController": false}], "supportsControllersDiscrimination": false, "granularity": 1000, "maxX": 16.0, "title": "Latencies Vs Request"}},
    getOptions: function() {
        return{
            series: {
                lines: {
                    show: false
                },
                points: {
                    show: true
                }
            },
            xaxis: {
                axisLabel: "Global number of requests per second",
                axisLabelUseCanvas: true,
                axisLabelFontSizePixels: 12,
                axisLabelFontFamily: 'Verdana, Arial',
                axisLabelPadding: 20,
            },
            yaxis: {
                axisLabel: "Median Latency in ms",
                axisLabelUseCanvas: true,
                axisLabelFontSizePixels: 12,
                axisLabelFontFamily: 'Verdana, Arial',
                axisLabelPadding: 20,
            },
            legend: { noColumns: 2,show: true, container: '#legendLatencyVsRequest' },
            selection: {
                mode: 'xy'
            },
            grid: {
                hoverable: true // IMPORTANT! this is needed for tooltip to work
            },
            tooltip: true,
            tooltipOpts: {
                content: "%s : Median Latency time at %x req/s was %y ms"
            },
            colors: ["#9ACD32", "#FF6347"]
        };
    },
    createGraph: function () {
        var data = this.data;
        var dataset = prepareData(data.result.series, $("#choicesLatencyVsRequest"));
        var options = this.getOptions();
        prepareOptions(options, data);
        $.plot($("#flotLatenciesVsRequest"), dataset, options);
        // setup overview
        $.plot($("#overviewLatenciesVsRequest"), dataset, prepareOverviewOptions(options));
    }
};

// Latencies vs Request
function refreshLatenciesVsRequest() {
        var infos = latenciesVsRequestInfos;
        prepareSeries(infos.data);
        if(isGraph($("#flotLatenciesVsRequest"))){
            infos.createGraph();
        }else{
            var choiceContainer = $("#choicesLatencyVsRequest");
            createLegend(choiceContainer, infos);
            infos.createGraph();
            setGraphZoomable("#flotLatenciesVsRequest", "#overviewLatenciesVsRequest");
            $('#footerLatenciesVsRequest .legendColorBox > div').each(function(i){
                $(this).clone().prependTo(choiceContainer.find("li").eq(i));
            });
        }
};

var hitsPerSecondInfos = {
        data: {"result": {"minY": 1.4833333333333334, "minX": 1.79666724E12, "maxY": 6.1, "series": [{"data": [[1.79666736E12, 6.083333333333333], [1.79666754E12, 3.216666666666667], [1.79666724E12, 1.4833333333333334], [1.79666742E12, 5.983333333333333], [1.7966673E12, 6.1], [1.79666748E12, 5.566666666666666]], "isOverall": false, "label": "hitsPerSecond", "isController": false}], "supportsControllersDiscrimination": false, "granularity": 60000, "maxX": 1.79666754E12, "title": "Hits Per Second"}},
        getOptions: function() {
            return {
                series: {
                    lines: {
                        show: true
                    },
                    points: {
                        show: true
                    }
                },
                xaxis: {
                    mode: "time",
                    timeformat: getTimeFormat(this.data.result.granularity),
                    axisLabel: getElapsedTimeLabel(this.data.result.granularity),
                    axisLabelUseCanvas: true,
                    axisLabelFontSizePixels: 12,
                    axisLabelFontFamily: 'Verdana, Arial',
                    axisLabelPadding: 20,
                },
                yaxis: {
                    axisLabel: "Number of hits / sec",
                    axisLabelUseCanvas: true,
                    axisLabelFontSizePixels: 12,
                    axisLabelFontFamily: 'Verdana, Arial',
                    axisLabelPadding: 20
                },
                legend: {
                    noColumns: 2,
                    show: true,
                    container: "#legendHitsPerSecond"
                },
                selection: {
                    mode : 'xy'
                },
                grid: {
                    hoverable: true // IMPORTANT! this is needed for tooltip to
                                    // work
                },
                tooltip: true,
                tooltipOpts: {
                    content: "%s at %x was %y.2 hits/sec"
                }
            };
        },
        createGraph: function createGraph() {
            var data = this.data;
            var dataset = prepareData(data.result.series, $("#choicesHitsPerSecond"));
            var options = this.getOptions();
            prepareOptions(options, data);
            $.plot($("#flotHitsPerSecond"), dataset, options);
            // setup overview
            $.plot($("#overviewHitsPerSecond"), dataset, prepareOverviewOptions(options));
        }
};

// Hits per second
function refreshHitsPerSecond(fixTimestamps) {
    var infos = hitsPerSecondInfos;
    prepareSeries(infos.data);
    if(fixTimestamps) {
        fixTimeStamps(infos.data.result.series, -28800000);
    }
    if (isGraph($("#flotHitsPerSecond"))){
        infos.createGraph();
    }else{
        var choiceContainer = $("#choicesHitsPerSecond");
        createLegend(choiceContainer, infos);
        infos.createGraph();
        setGraphZoomable("#flotHitsPerSecond", "#overviewHitsPerSecond");
        $('#footerHitsPerSecond .legendColorBox > div').each(function(i){
            $(this).clone().prependTo(choiceContainer.find("li").eq(i));
        });
    }
}

var codesPerSecondInfos = {
        data: {"result": {"minY": 0.2833333333333333, "minX": 1.79666724E12, "maxY": 6.083333333333333, "series": [{"data": [[1.79666736E12, 6.083333333333333], [1.79666754E12, 2.6333333333333333], [1.79666724E12, 0.2833333333333333], [1.79666742E12, 5.466666666666667], [1.7966673E12, 5.633333333333334], [1.79666748E12, 3.466666666666667]], "isOverall": false, "label": "200", "isController": false}, {"data": [[1.79666754E12, 2.25], [1.79666742E12, 0.5166666666666667], [1.79666748E12, 2.1]], "isOverall": false, "label": "500", "isController": false}], "supportsControllersDiscrimination": false, "granularity": 60000, "maxX": 1.79666754E12, "title": "Codes Per Second"}},
        getOptions: function(){
            return {
                series: {
                    lines: {
                        show: true
                    },
                    points: {
                        show: true
                    }
                },
                xaxis: {
                    mode: "time",
                    timeformat: getTimeFormat(this.data.result.granularity),
                    axisLabel: getElapsedTimeLabel(this.data.result.granularity),
                    axisLabelUseCanvas: true,
                    axisLabelFontSizePixels: 12,
                    axisLabelFontFamily: 'Verdana, Arial',
                    axisLabelPadding: 20,
                },
                yaxis: {
                    axisLabel: "Number of responses / sec",
                    axisLabelUseCanvas: true,
                    axisLabelFontSizePixels: 12,
                    axisLabelFontFamily: 'Verdana, Arial',
                    axisLabelPadding: 20,
                },
                legend: {
                    noColumns: 2,
                    show: true,
                    container: "#legendCodesPerSecond"
                },
                selection: {
                    mode: 'xy'
                },
                grid: {
                    hoverable: true // IMPORTANT! this is needed for tooltip to
                                    // work
                },
                tooltip: true,
                tooltipOpts: {
                    content: "Number of Response Codes %s at %x was %y.2 responses / sec"
                }
            };
        },
    createGraph: function() {
        var data = this.data;
        var dataset = prepareData(data.result.series, $("#choicesCodesPerSecond"));
        var options = this.getOptions();
        prepareOptions(options, data);
        $.plot($("#flotCodesPerSecond"), dataset, options);
        // setup overview
        $.plot($("#overviewCodesPerSecond"), dataset, prepareOverviewOptions(options));
    }
};

// Codes per second
function refreshCodesPerSecond(fixTimestamps) {
    var infos = codesPerSecondInfos;
    prepareSeries(infos.data);
    if(fixTimestamps) {
        fixTimeStamps(infos.data.result.series, -28800000);
    }
    if(isGraph($("#flotCodesPerSecond"))){
        infos.createGraph();
    }else{
        var choiceContainer = $("#choicesCodesPerSecond");
        createLegend(choiceContainer, infos);
        infos.createGraph();
        setGraphZoomable("#flotCodesPerSecond", "#overviewCodesPerSecond");
        $('#footerCodesPerSecond .legendColorBox > div').each(function(i){
            $(this).clone().prependTo(choiceContainer.find("li").eq(i));
        });
    }
};

var transactionsPerSecondInfos = {
        data: {"result": {"minY": 0.2833333333333333, "minX": 1.79666724E12, "maxY": 6.083333333333333, "series": [{"data": [[1.79666736E12, 6.083333333333333], [1.79666754E12, 2.6333333333333333], [1.79666724E12, 0.2833333333333333], [1.79666742E12, 5.466666666666667], [1.7966673E12, 5.633333333333334], [1.79666748E12, 3.466666666666667]], "isOverall": false, "label": "AI request completed-success", "isController": false}, {"data": [[1.79666754E12, 2.25], [1.79666742E12, 0.5166666666666667], [1.79666748E12, 2.1]], "isOverall": false, "label": "AI request completed-failure", "isController": false}], "supportsControllersDiscrimination": true, "granularity": 60000, "maxX": 1.79666754E12, "title": "Transactions Per Second"}},
        getOptions: function(){
            return {
                series: {
                    lines: {
                        show: true
                    },
                    points: {
                        show: true
                    }
                },
                xaxis: {
                    mode: "time",
                    timeformat: getTimeFormat(this.data.result.granularity),
                    axisLabel: getElapsedTimeLabel(this.data.result.granularity),
                    axisLabelUseCanvas: true,
                    axisLabelFontSizePixels: 12,
                    axisLabelFontFamily: 'Verdana, Arial',
                    axisLabelPadding: 20,
                },
                yaxis: {
                    axisLabel: "Number of transactions / sec",
                    axisLabelUseCanvas: true,
                    axisLabelFontSizePixels: 12,
                    axisLabelFontFamily: 'Verdana, Arial',
                    axisLabelPadding: 20
                },
                legend: {
                    noColumns: 2,
                    show: true,
                    container: "#legendTransactionsPerSecond"
                },
                selection: {
                    mode: 'xy'
                },
                grid: {
                    hoverable: true // IMPORTANT! this is needed for tooltip to
                                    // work
                },
                tooltip: true,
                tooltipOpts: {
                    content: "%s at %x was %y transactions / sec"
                }
            };
        },
    createGraph: function () {
        var data = this.data;
        var dataset = prepareData(data.result.series, $("#choicesTransactionsPerSecond"));
        var options = this.getOptions();
        prepareOptions(options, data);
        $.plot($("#flotTransactionsPerSecond"), dataset, options);
        // setup overview
        $.plot($("#overviewTransactionsPerSecond"), dataset, prepareOverviewOptions(options));
    }
};

// Transactions per second
function refreshTransactionsPerSecond(fixTimestamps) {
    var infos = transactionsPerSecondInfos;
    prepareSeries(infos.data);
    if(infos.data.result.series.length == 0) {
        setEmptyGraph("#bodyTransactionsPerSecond");
        return;
    }
    if(fixTimestamps) {
        fixTimeStamps(infos.data.result.series, -28800000);
    }
    if(isGraph($("#flotTransactionsPerSecond"))){
        infos.createGraph();
    }else{
        var choiceContainer = $("#choicesTransactionsPerSecond");
        createLegend(choiceContainer, infos);
        infos.createGraph();
        setGraphZoomable("#flotTransactionsPerSecond", "#overviewTransactionsPerSecond");
        $('#footerTransactionsPerSecond .legendColorBox > div').each(function(i){
            $(this).clone().prependTo(choiceContainer.find("li").eq(i));
        });
    }
};

var totalTPSInfos = {
        data: {"result": {"minY": 0.2833333333333333, "minX": 1.79666724E12, "maxY": 6.083333333333333, "series": [{"data": [[1.79666736E12, 6.083333333333333], [1.79666754E12, 2.6333333333333333], [1.79666724E12, 0.2833333333333333], [1.79666742E12, 5.466666666666667], [1.7966673E12, 5.633333333333334], [1.79666748E12, 3.466666666666667]], "isOverall": false, "label": "Transaction-success", "isController": false}, {"data": [[1.79666754E12, 2.25], [1.79666742E12, 0.5166666666666667], [1.79666748E12, 2.1]], "isOverall": false, "label": "Transaction-failure", "isController": false}], "supportsControllersDiscrimination": true, "granularity": 60000, "maxX": 1.79666754E12, "title": "Total Transactions Per Second"}},
        getOptions: function(){
            return {
                series: {
                    lines: {
                        show: true
                    },
                    points: {
                        show: true
                    }
                },
                xaxis: {
                    mode: "time",
                    timeformat: getTimeFormat(this.data.result.granularity),
                    axisLabel: getElapsedTimeLabel(this.data.result.granularity),
                    axisLabelUseCanvas: true,
                    axisLabelFontSizePixels: 12,
                    axisLabelFontFamily: 'Verdana, Arial',
                    axisLabelPadding: 20,
                },
                yaxis: {
                    axisLabel: "Number of transactions / sec",
                    axisLabelUseCanvas: true,
                    axisLabelFontSizePixels: 12,
                    axisLabelFontFamily: 'Verdana, Arial',
                    axisLabelPadding: 20
                },
                legend: {
                    noColumns: 2,
                    show: true,
                    container: "#legendTotalTPS"
                },
                selection: {
                    mode: 'xy'
                },
                grid: {
                    hoverable: true // IMPORTANT! this is needed for tooltip to
                                    // work
                },
                tooltip: true,
                tooltipOpts: {
                    content: "%s at %x was %y transactions / sec"
                },
                colors: ["#9ACD32", "#FF6347"]
            };
        },
    createGraph: function () {
        var data = this.data;
        var dataset = prepareData(data.result.series, $("#choicesTotalTPS"));
        var options = this.getOptions();
        prepareOptions(options, data);
        $.plot($("#flotTotalTPS"), dataset, options);
        // setup overview
        $.plot($("#overviewTotalTPS"), dataset, prepareOverviewOptions(options));
    }
};

// Total Transactions per second
function refreshTotalTPS(fixTimestamps) {
    var infos = totalTPSInfos;
    // We want to ignore seriesFilter
    prepareSeries(infos.data, false, true);
    if(fixTimestamps) {
        fixTimeStamps(infos.data.result.series, -28800000);
    }
    if(isGraph($("#flotTotalTPS"))){
        infos.createGraph();
    }else{
        var choiceContainer = $("#choicesTotalTPS");
        createLegend(choiceContainer, infos);
        infos.createGraph();
        setGraphZoomable("#flotTotalTPS", "#overviewTotalTPS");
        $('#footerTotalTPS .legendColorBox > div').each(function(i){
            $(this).clone().prependTo(choiceContainer.find("li").eq(i));
        });
    }
};

// Collapse the graph matching the specified DOM element depending the collapsed
// status
function collapse(elem, collapsed){
    if(collapsed){
        $(elem).parent().find(".fa-chevron-up").removeClass("fa-chevron-up").addClass("fa-chevron-down");
    } else {
        $(elem).parent().find(".fa-chevron-down").removeClass("fa-chevron-down").addClass("fa-chevron-up");
        if (elem.id == "bodyBytesThroughputOverTime") {
            if (isGraph($(elem).find('.flot-chart-content')) == false) {
                refreshBytesThroughputOverTime(true);
            }
            document.location.href="#bytesThroughputOverTime";
        } else if (elem.id == "bodyLatenciesOverTime") {
            if (isGraph($(elem).find('.flot-chart-content')) == false) {
                refreshLatenciesOverTime(true);
            }
            document.location.href="#latenciesOverTime";
        } else if (elem.id == "bodyCustomGraph") {
            if (isGraph($(elem).find('.flot-chart-content')) == false) {
                refreshCustomGraph(true);
            }
            document.location.href="#responseCustomGraph";
        } else if (elem.id == "bodyConnectTimeOverTime") {
            if (isGraph($(elem).find('.flot-chart-content')) == false) {
                refreshConnectTimeOverTime(true);
            }
            document.location.href="#connectTimeOverTime";
        } else if (elem.id == "bodyResponseTimePercentilesOverTime") {
            if (isGraph($(elem).find('.flot-chart-content')) == false) {
                refreshResponseTimePercentilesOverTime(true);
            }
            document.location.href="#responseTimePercentilesOverTime";
        } else if (elem.id == "bodyResponseTimeDistribution") {
            if (isGraph($(elem).find('.flot-chart-content')) == false) {
                refreshResponseTimeDistribution();
            }
            document.location.href="#responseTimeDistribution" ;
        } else if (elem.id == "bodySyntheticResponseTimeDistribution") {
            if (isGraph($(elem).find('.flot-chart-content')) == false) {
                refreshSyntheticResponseTimeDistribution();
            }
            document.location.href="#syntheticResponseTimeDistribution" ;
        } else if (elem.id == "bodyActiveThreadsOverTime") {
            if (isGraph($(elem).find('.flot-chart-content')) == false) {
                refreshActiveThreadsOverTime(true);
            }
            document.location.href="#activeThreadsOverTime";
        } else if (elem.id == "bodyTimeVsThreads") {
            if (isGraph($(elem).find('.flot-chart-content')) == false) {
                refreshTimeVsThreads();
            }
            document.location.href="#timeVsThreads" ;
        } else if (elem.id == "bodyCodesPerSecond") {
            if (isGraph($(elem).find('.flot-chart-content')) == false) {
                refreshCodesPerSecond(true);
            }
            document.location.href="#codesPerSecond";
        } else if (elem.id == "bodyTransactionsPerSecond") {
            if (isGraph($(elem).find('.flot-chart-content')) == false) {
                refreshTransactionsPerSecond(true);
            }
            document.location.href="#transactionsPerSecond";
        } else if (elem.id == "bodyTotalTPS") {
            if (isGraph($(elem).find('.flot-chart-content')) == false) {
                refreshTotalTPS(true);
            }
            document.location.href="#totalTPS";
        } else if (elem.id == "bodyResponseTimeVsRequest") {
            if (isGraph($(elem).find('.flot-chart-content')) == false) {
                refreshResponseTimeVsRequest();
            }
            document.location.href="#responseTimeVsRequest";
        } else if (elem.id == "bodyLatenciesVsRequest") {
            if (isGraph($(elem).find('.flot-chart-content')) == false) {
                refreshLatenciesVsRequest();
            }
            document.location.href="#latencyVsRequest";
        }
    }
}

/*
 * Activates or deactivates all series of the specified graph (represented by id parameter)
 * depending on checked argument.
 */
function toggleAll(id, checked){
    var placeholder = document.getElementById(id);

    var cases = $(placeholder).find(':checkbox');
    cases.prop('checked', checked);
    $(cases).parent().children().children().toggleClass("legend-disabled", !checked);

    var choiceContainer;
    if ( id == "choicesBytesThroughputOverTime"){
        choiceContainer = $("#choicesBytesThroughputOverTime");
        refreshBytesThroughputOverTime(false);
    } else if(id == "choicesResponseTimesOverTime"){
        choiceContainer = $("#choicesResponseTimesOverTime");
        refreshResponseTimeOverTime(false);
    }else if(id == "choicesResponseCustomGraph"){
        choiceContainer = $("#choicesResponseCustomGraph");
        refreshCustomGraph(false);
    } else if ( id == "choicesLatenciesOverTime"){
        choiceContainer = $("#choicesLatenciesOverTime");
        refreshLatenciesOverTime(false);
    } else if ( id == "choicesConnectTimeOverTime"){
        choiceContainer = $("#choicesConnectTimeOverTime");
        refreshConnectTimeOverTime(false);
    } else if ( id == "choicesResponseTimePercentilesOverTime"){
        choiceContainer = $("#choicesResponseTimePercentilesOverTime");
        refreshResponseTimePercentilesOverTime(false);
    } else if ( id == "choicesResponseTimePercentiles"){
        choiceContainer = $("#choicesResponseTimePercentiles");
        refreshResponseTimePercentiles();
    } else if(id == "choicesActiveThreadsOverTime"){
        choiceContainer = $("#choicesActiveThreadsOverTime");
        refreshActiveThreadsOverTime(false);
    } else if ( id == "choicesTimeVsThreads"){
        choiceContainer = $("#choicesTimeVsThreads");
        refreshTimeVsThreads();
    } else if ( id == "choicesSyntheticResponseTimeDistribution"){
        choiceContainer = $("#choicesSyntheticResponseTimeDistribution");
        refreshSyntheticResponseTimeDistribution();
    } else if ( id == "choicesResponseTimeDistribution"){
        choiceContainer = $("#choicesResponseTimeDistribution");
        refreshResponseTimeDistribution();
    } else if ( id == "choicesHitsPerSecond"){
        choiceContainer = $("#choicesHitsPerSecond");
        refreshHitsPerSecond(false);
    } else if(id == "choicesCodesPerSecond"){
        choiceContainer = $("#choicesCodesPerSecond");
        refreshCodesPerSecond(false);
    } else if ( id == "choicesTransactionsPerSecond"){
        choiceContainer = $("#choicesTransactionsPerSecond");
        refreshTransactionsPerSecond(false);
    } else if ( id == "choicesTotalTPS"){
        choiceContainer = $("#choicesTotalTPS");
        refreshTotalTPS(false);
    } else if ( id == "choicesResponseTimeVsRequest"){
        choiceContainer = $("#choicesResponseTimeVsRequest");
        refreshResponseTimeVsRequest();
    } else if ( id == "choicesLatencyVsRequest"){
        choiceContainer = $("#choicesLatencyVsRequest");
        refreshLatenciesVsRequest();
    }
    var color = checked ? "black" : "#818181";
    if(choiceContainer != null) {
        choiceContainer.find("label").each(function(){
            this.style.color = color;
        });
    }
}

