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
        data: {"result": {"minY": 43.0, "minX": 0.0, "maxY": 18714.0, "series": [{"data": [[0.0, 43.0], [0.1, 1804.0], [0.2, 2032.0], [0.3, 2051.0], [0.4, 2984.0], [0.5, 3001.0], [0.6, 3662.0], [0.7, 4040.0], [0.8, 4141.0], [0.9, 4255.0], [1.0, 4328.0], [1.1, 4360.0], [1.2, 4385.0], [1.3, 4482.0], [1.4, 4536.0], [1.5, 4734.0], [1.6, 4789.0], [1.7, 4835.0], [1.8, 5423.0], [1.9, 5521.0], [2.0, 5549.0], [2.1, 5694.0], [2.2, 5702.0], [2.3, 5711.0], [2.4, 5747.0], [2.5, 5756.0], [2.6, 5780.0], [2.7, 5792.0], [2.8, 5804.0], [2.9, 5815.0], [3.0, 5845.0], [3.1, 5882.0], [3.2, 5890.0], [3.3, 5928.0], [3.4, 5946.0], [3.5, 5958.0], [3.6, 6021.0], [3.7, 6043.0], [3.8, 6097.0], [3.9, 6675.0], [4.0, 6816.0], [4.1, 6917.0], [4.2, 6991.0], [4.3, 7014.0], [4.4, 7019.0], [4.5, 7074.0], [4.6, 7097.0], [4.7, 7126.0], [4.8, 7157.0], [4.9, 7276.0], [5.0, 7335.0], [5.1, 7433.0], [5.2, 7478.0], [5.3, 7494.0], [5.4, 7500.0], [5.5, 7521.0], [5.6, 7542.0], [5.7, 7584.0], [5.8, 7615.0], [5.9, 7637.0], [6.0, 7667.0], [6.1, 7671.0], [6.2, 7685.0], [6.3, 7740.0], [6.4, 7818.0], [6.5, 7858.0], [6.6, 7890.0], [6.7, 7892.0], [6.8, 7900.0], [6.9, 7903.0], [7.0, 7918.0], [7.1, 7926.0], [7.2, 7940.0], [7.3, 7951.0], [7.4, 7954.0], [7.5, 7991.0], [7.6, 8030.0], [7.7, 8062.0], [7.8, 8067.0], [7.9, 8094.0], [8.0, 8128.0], [8.1, 8148.0], [8.2, 8152.0], [8.3, 8159.0], [8.4, 8184.0], [8.5, 8188.0], [8.6, 8195.0], [8.7, 8241.0], [8.8, 8254.0], [8.9, 8268.0], [9.0, 8269.0], [9.1, 8290.0], [9.2, 8376.0], [9.3, 8428.0], [9.4, 8463.0], [9.5, 8471.0], [9.6, 8481.0], [9.7, 8503.0], [9.8, 8509.0], [9.9, 8543.0], [10.0, 8558.0], [10.1, 8572.0], [10.2, 8579.0], [10.3, 8609.0], [10.4, 8613.0], [10.5, 8645.0], [10.6, 8653.0], [10.7, 8681.0], [10.8, 8704.0], [10.9, 8707.0], [11.0, 8713.0], [11.1, 8720.0], [11.2, 8735.0], [11.3, 8738.0], [11.4, 8753.0], [11.5, 8755.0], [11.6, 8764.0], [11.7, 8784.0], [11.8, 8795.0], [11.9, 8806.0], [12.0, 8808.0], [12.1, 8823.0], [12.2, 8836.0], [12.3, 8861.0], [12.4, 8863.0], [12.5, 8870.0], [12.6, 8885.0], [12.7, 8893.0], [12.8, 8904.0], [12.9, 8910.0], [13.0, 8919.0], [13.1, 8923.0], [13.2, 8935.0], [13.3, 8945.0], [13.4, 8948.0], [13.5, 8970.0], [13.6, 8971.0], [13.7, 8972.0], [13.8, 8983.0], [13.9, 8997.0], [14.0, 9021.0], [14.1, 9056.0], [14.2, 9063.0], [14.3, 9067.0], [14.4, 9079.0], [14.5, 9087.0], [14.6, 9104.0], [14.7, 9107.0], [14.8, 9115.0], [14.9, 9147.0], [15.0, 9170.0], [15.1, 9177.0], [15.2, 9179.0], [15.3, 9187.0], [15.4, 9191.0], [15.5, 9201.0], [15.6, 9213.0], [15.7, 9221.0], [15.8, 9225.0], [15.9, 9233.0], [16.0, 9243.0], [16.1, 9251.0], [16.2, 9257.0], [16.3, 9263.0], [16.4, 9276.0], [16.5, 9279.0], [16.6, 9285.0], [16.7, 9288.0], [16.8, 9291.0], [16.9, 9296.0], [17.0, 9299.0], [17.1, 9314.0], [17.2, 9316.0], [17.3, 9340.0], [17.4, 9354.0], [17.5, 9361.0], [17.6, 9374.0], [17.7, 9384.0], [17.8, 9385.0], [17.9, 9386.0], [18.0, 9388.0], [18.1, 9391.0], [18.2, 9398.0], [18.3, 9408.0], [18.4, 9410.0], [18.5, 9437.0], [18.6, 9442.0], [18.7, 9444.0], [18.8, 9450.0], [18.9, 9456.0], [19.0, 9476.0], [19.1, 9484.0], [19.2, 9529.0], [19.3, 9546.0], [19.4, 9551.0], [19.5, 9560.0], [19.6, 9566.0], [19.7, 9572.0], [19.8, 9588.0], [19.9, 9595.0], [20.0, 9607.0], [20.1, 9623.0], [20.2, 9656.0], [20.3, 9665.0], [20.4, 9669.0], [20.5, 9682.0], [20.6, 9703.0], [20.7, 9716.0], [20.8, 9728.0], [20.9, 9740.0], [21.0, 9795.0], [21.1, 9800.0], [21.2, 9814.0], [21.3, 9865.0], [21.4, 9886.0], [21.5, 9923.0], [21.6, 9941.0], [21.7, 9974.0], [21.8, 10005.0], [21.9, 10011.0], [22.0, 10062.0], [22.1, 10140.0], [22.2, 10158.0], [22.3, 10163.0], [22.4, 10199.0], [22.5, 10203.0], [22.6, 10221.0], [22.7, 10242.0], [22.8, 10246.0], [22.9, 10257.0], [23.0, 10297.0], [23.1, 10301.0], [23.2, 10304.0], [23.3, 10330.0], [23.4, 10340.0], [23.5, 10340.0], [23.6, 10346.0], [23.7, 10360.0], [23.8, 10381.0], [23.9, 10393.0], [24.0, 10398.0], [24.1, 10400.0], [24.2, 10408.0], [24.3, 10417.0], [24.4, 10426.0], [24.5, 10427.0], [24.6, 10434.0], [24.7, 10438.0], [24.8, 10448.0], [24.9, 10451.0], [25.0, 10451.0], [25.1, 10460.0], [25.2, 10462.0], [25.3, 10465.0], [25.4, 10475.0], [25.5, 10488.0], [25.6, 10522.0], [25.7, 10539.0], [25.8, 10554.0], [25.9, 10566.0], [26.0, 10578.0], [26.1, 10586.0], [26.2, 10593.0], [26.3, 10620.0], [26.4, 10634.0], [26.5, 10662.0], [26.6, 10669.0], [26.7, 10675.0], [26.8, 10675.0], [26.9, 10693.0], [27.0, 10696.0], [27.1, 10710.0], [27.2, 10731.0], [27.3, 10739.0], [27.4, 10755.0], [27.5, 10767.0], [27.6, 10770.0], [27.7, 10778.0], [27.8, 10790.0], [27.9, 10800.0], [28.0, 10804.0], [28.1, 10825.0], [28.2, 10837.0], [28.3, 10844.0], [28.4, 10849.0], [28.5, 10854.0], [28.6, 10855.0], [28.7, 10864.0], [28.8, 10870.0], [28.9, 10874.0], [29.0, 10889.0], [29.1, 10892.0], [29.2, 10900.0], [29.3, 10910.0], [29.4, 10916.0], [29.5, 10926.0], [29.6, 10942.0], [29.7, 10943.0], [29.8, 10950.0], [29.9, 10959.0], [30.0, 10962.0], [30.1, 10969.0], [30.2, 10982.0], [30.3, 10984.0], [30.4, 10999.0], [30.5, 11005.0], [30.6, 11006.0], [30.7, 11012.0], [30.8, 11015.0], [30.9, 11017.0], [31.0, 11024.0], [31.1, 11045.0], [31.2, 11050.0], [31.3, 11053.0], [31.4, 11065.0], [31.5, 11072.0], [31.6, 11081.0], [31.7, 11083.0], [31.8, 11086.0], [31.9, 11086.0], [32.0, 11089.0], [32.1, 11096.0], [32.2, 11102.0], [32.3, 11118.0], [32.4, 11123.0], [32.5, 11126.0], [32.6, 11132.0], [32.7, 11139.0], [32.8, 11141.0], [32.9, 11149.0], [33.0, 11167.0], [33.1, 11175.0], [33.2, 11177.0], [33.3, 11178.0], [33.4, 11181.0], [33.5, 11183.0], [33.6, 11199.0], [33.7, 11208.0], [33.8, 11218.0], [33.9, 11221.0], [34.0, 11225.0], [34.1, 11235.0], [34.2, 11242.0], [34.3, 11259.0], [34.4, 11270.0], [34.5, 11285.0], [34.6, 11295.0], [34.7, 11297.0], [34.8, 11303.0], [34.9, 11313.0], [35.0, 11320.0], [35.1, 11320.0], [35.2, 11333.0], [35.3, 11336.0], [35.4, 11340.0], [35.5, 11343.0], [35.6, 11356.0], [35.7, 11370.0], [35.8, 11373.0], [35.9, 11382.0], [36.0, 11394.0], [36.1, 11404.0], [36.2, 11423.0], [36.3, 11438.0], [36.4, 11445.0], [36.5, 11449.0], [36.6, 11453.0], [36.7, 11456.0], [36.8, 11467.0], [36.9, 11477.0], [37.0, 11482.0], [37.1, 11505.0], [37.2, 11511.0], [37.3, 11523.0], [37.4, 11539.0], [37.5, 11557.0], [37.6, 11575.0], [37.7, 11577.0], [37.8, 11583.0], [37.9, 11593.0], [38.0, 11596.0], [38.1, 11598.0], [38.2, 11603.0], [38.3, 11617.0], [38.4, 11630.0], [38.5, 11632.0], [38.6, 11636.0], [38.7, 11637.0], [38.8, 11647.0], [38.9, 11657.0], [39.0, 11661.0], [39.1, 11668.0], [39.2, 11674.0], [39.3, 11676.0], [39.4, 11678.0], [39.5, 11684.0], [39.6, 11692.0], [39.7, 11694.0], [39.8, 11700.0], [39.9, 11704.0], [40.0, 11711.0], [40.1, 11719.0], [40.2, 11722.0], [40.3, 11724.0], [40.4, 11727.0], [40.5, 11728.0], [40.6, 11732.0], [40.7, 11740.0], [40.8, 11746.0], [40.9, 11760.0], [41.0, 11773.0], [41.1, 11777.0], [41.2, 11779.0], [41.3, 11783.0], [41.4, 11798.0], [41.5, 11807.0], [41.6, 11809.0], [41.7, 11813.0], [41.8, 11824.0], [41.9, 11836.0], [42.0, 11848.0], [42.1, 11856.0], [42.2, 11857.0], [42.3, 11861.0], [42.4, 11870.0], [42.5, 11877.0], [42.6, 11887.0], [42.7, 11895.0], [42.8, 11905.0], [42.9, 11911.0], [43.0, 11926.0], [43.1, 11935.0], [43.2, 11937.0], [43.3, 11946.0], [43.4, 11953.0], [43.5, 11964.0], [43.6, 11977.0], [43.7, 11993.0], [43.8, 12000.0], [43.9, 12011.0], [44.0, 12023.0], [44.1, 12029.0], [44.2, 12034.0], [44.3, 12053.0], [44.4, 12102.0], [44.5, 12108.0], [44.6, 12112.0], [44.7, 12118.0], [44.8, 12127.0], [44.9, 12150.0], [45.0, 12163.0], [45.1, 12184.0], [45.2, 12199.0], [45.3, 12212.0], [45.4, 12219.0], [45.5, 12230.0], [45.6, 12237.0], [45.7, 12245.0], [45.8, 12248.0], [45.9, 12263.0], [46.0, 12279.0], [46.1, 12284.0], [46.2, 12293.0], [46.3, 12299.0], [46.4, 12305.0], [46.5, 12320.0], [46.6, 12331.0], [46.7, 12337.0], [46.8, 12343.0], [46.9, 12353.0], [47.0, 12366.0], [47.1, 12380.0], [47.2, 12392.0], [47.3, 12405.0], [47.4, 12408.0], [47.5, 12414.0], [47.6, 12428.0], [47.7, 12436.0], [47.8, 12451.0], [47.9, 12468.0], [48.0, 12480.0], [48.1, 12486.0], [48.2, 12490.0], [48.3, 12510.0], [48.4, 12526.0], [48.5, 12529.0], [48.6, 12547.0], [48.7, 12581.0], [48.8, 12584.0], [48.9, 12602.0], [49.0, 12605.0], [49.1, 12612.0], [49.2, 12624.0], [49.3, 12629.0], [49.4, 12634.0], [49.5, 12650.0], [49.6, 12656.0], [49.7, 12665.0], [49.8, 12683.0], [49.9, 12697.0], [50.0, 12722.0], [50.1, 12739.0], [50.2, 12759.0], [50.3, 12769.0], [50.4, 12777.0], [50.5, 12787.0], [50.6, 12792.0], [50.7, 12799.0], [50.8, 12805.0], [50.9, 12813.0], [51.0, 12837.0], [51.1, 12841.0], [51.2, 12848.0], [51.3, 12851.0], [51.4, 12861.0], [51.5, 12863.0], [51.6, 12868.0], [51.7, 12885.0], [51.8, 12897.0], [51.9, 12899.0], [52.0, 12906.0], [52.1, 12916.0], [52.2, 12931.0], [52.3, 12941.0], [52.4, 12955.0], [52.5, 12962.0], [52.6, 12967.0], [52.7, 12977.0], [52.8, 12981.0], [52.9, 13009.0], [53.0, 13011.0], [53.1, 13016.0], [53.2, 13031.0], [53.3, 13042.0], [53.4, 13049.0], [53.5, 13060.0], [53.6, 13061.0], [53.7, 13067.0], [53.8, 13087.0], [53.9, 13090.0], [54.0, 13092.0], [54.1, 13107.0], [54.2, 13115.0], [54.3, 13117.0], [54.4, 13127.0], [54.5, 13129.0], [54.6, 13137.0], [54.7, 13150.0], [54.8, 13155.0], [54.9, 13164.0], [55.0, 13167.0], [55.1, 13172.0], [55.2, 13179.0], [55.3, 13189.0], [55.4, 13198.0], [55.5, 13204.0], [55.6, 13215.0], [55.7, 13226.0], [55.8, 13230.0], [55.9, 13233.0], [56.0, 13234.0], [56.1, 13236.0], [56.2, 13243.0], [56.3, 13255.0], [56.4, 13263.0], [56.5, 13270.0], [56.6, 13274.0], [56.7, 13278.0], [56.8, 13286.0], [56.9, 13293.0], [57.0, 13296.0], [57.1, 13303.0], [57.2, 13308.0], [57.3, 13313.0], [57.4, 13322.0], [57.5, 13327.0], [57.6, 13331.0], [57.7, 13333.0], [57.8, 13356.0], [57.9, 13361.0], [58.0, 13376.0], [58.1, 13388.0], [58.2, 13388.0], [58.3, 13395.0], [58.4, 13402.0], [58.5, 13407.0], [58.6, 13413.0], [58.7, 13419.0], [58.8, 13430.0], [58.9, 13436.0], [59.0, 13451.0], [59.1, 13462.0], [59.2, 13470.0], [59.3, 13478.0], [59.4, 13480.0], [59.5, 13483.0], [59.6, 13489.0], [59.7, 13489.0], [59.8, 13497.0], [59.9, 13512.0], [60.0, 13518.0], [60.1, 13522.0], [60.2, 13531.0], [60.3, 13535.0], [60.4, 13541.0], [60.5, 13545.0], [60.6, 13553.0], [60.7, 13554.0], [60.8, 13558.0], [60.9, 13561.0], [61.0, 13567.0], [61.1, 13580.0], [61.2, 13590.0], [61.3, 13592.0], [61.4, 13593.0], [61.5, 13595.0], [61.6, 13596.0], [61.7, 13598.0], [61.8, 13602.0], [61.9, 13606.0], [62.0, 13611.0], [62.1, 13612.0], [62.2, 13615.0], [62.3, 13624.0], [62.4, 13637.0], [62.5, 13638.0], [62.6, 13642.0], [62.7, 13646.0], [62.8, 13651.0], [62.9, 13654.0], [63.0, 13657.0], [63.1, 13657.0], [63.2, 13660.0], [63.3, 13664.0], [63.4, 13667.0], [63.5, 13674.0], [63.6, 13678.0], [63.7, 13680.0], [63.8, 13681.0], [63.9, 13688.0], [64.0, 13692.0], [64.1, 13694.0], [64.2, 13698.0], [64.3, 13699.0], [64.4, 13705.0], [64.5, 13717.0], [64.6, 13723.0], [64.7, 13732.0], [64.8, 13736.0], [64.9, 13738.0], [65.0, 13740.0], [65.1, 13742.0], [65.2, 13746.0], [65.3, 13748.0], [65.4, 13755.0], [65.5, 13759.0], [65.6, 13769.0], [65.7, 13779.0], [65.8, 13780.0], [65.9, 13781.0], [66.0, 13785.0], [66.1, 13791.0], [66.2, 13795.0], [66.3, 13798.0], [66.4, 13799.0], [66.5, 13805.0], [66.6, 13812.0], [66.7, 13813.0], [66.8, 13822.0], [66.9, 13832.0], [67.0, 13837.0], [67.1, 13837.0], [67.2, 13842.0], [67.3, 13855.0], [67.4, 13857.0], [67.5, 13863.0], [67.6, 13864.0], [67.7, 13870.0], [67.8, 13880.0], [67.9, 13882.0], [68.0, 13891.0], [68.1, 13901.0], [68.2, 13906.0], [68.3, 13908.0], [68.4, 13914.0], [68.5, 13921.0], [68.6, 13925.0], [68.7, 13932.0], [68.8, 13935.0], [68.9, 13944.0], [69.0, 13950.0], [69.1, 13953.0], [69.2, 13963.0], [69.3, 13969.0], [69.4, 13974.0], [69.5, 13981.0], [69.6, 13986.0], [69.7, 13990.0], [69.8, 13994.0], [69.9, 13999.0], [70.0, 14000.0], [70.1, 14008.0], [70.2, 14015.0], [70.3, 14021.0], [70.4, 14023.0], [70.5, 14032.0], [70.6, 14037.0], [70.7, 14040.0], [70.8, 14051.0], [70.9, 14053.0], [71.0, 14057.0], [71.1, 14063.0], [71.2, 14068.0], [71.3, 14069.0], [71.4, 14074.0], [71.5, 14078.0], [71.6, 14080.0], [71.7, 14090.0], [71.8, 14098.0], [71.9, 14106.0], [72.0, 14119.0], [72.1, 14125.0], [72.2, 14126.0], [72.3, 14131.0], [72.4, 14141.0], [72.5, 14141.0], [72.6, 14164.0], [72.7, 14168.0], [72.8, 14183.0], [72.9, 14198.0], [73.0, 14202.0], [73.1, 14208.0], [73.2, 14216.0], [73.3, 14219.0], [73.4, 14223.0], [73.5, 14234.0], [73.6, 14241.0], [73.7, 14242.0], [73.8, 14245.0], [73.9, 14287.0], [74.0, 14308.0], [74.1, 14333.0], [74.2, 14351.0], [74.3, 14365.0], [74.4, 14380.0], [74.5, 14397.0], [74.6, 14413.0], [74.7, 14420.0], [74.8, 14433.0], [74.9, 14439.0], [75.0, 14441.0], [75.1, 14442.0], [75.2, 14452.0], [75.3, 14454.0], [75.4, 14460.0], [75.5, 14474.0], [75.6, 14477.0], [75.7, 14486.0], [75.8, 14492.0], [75.9, 14496.0], [76.0, 14523.0], [76.1, 14530.0], [76.2, 14536.0], [76.3, 14544.0], [76.4, 14551.0], [76.5, 14564.0], [76.6, 14566.0], [76.7, 14569.0], [76.8, 14576.0], [76.9, 14580.0], [77.0, 14592.0], [77.1, 14602.0], [77.2, 14603.0], [77.3, 14619.0], [77.4, 14625.0], [77.5, 14633.0], [77.6, 14639.0], [77.7, 14645.0], [77.8, 14648.0], [77.9, 14660.0], [78.0, 14669.0], [78.1, 14686.0], [78.2, 14694.0], [78.3, 14717.0], [78.4, 14722.0], [78.5, 14729.0], [78.6, 14736.0], [78.7, 14743.0], [78.8, 14747.0], [78.9, 14751.0], [79.0, 14757.0], [79.1, 14766.0], [79.2, 14773.0], [79.3, 14781.0], [79.4, 14783.0], [79.5, 14787.0], [79.6, 14792.0], [79.7, 14812.0], [79.8, 14825.0], [79.9, 14828.0], [80.0, 14840.0], [80.1, 14850.0], [80.2, 14857.0], [80.3, 14862.0], [80.4, 14865.0], [80.5, 14868.0], [80.6, 14875.0], [80.7, 14893.0], [80.8, 14896.0], [80.9, 14899.0], [81.0, 14907.0], [81.1, 14909.0], [81.2, 14919.0], [81.3, 14921.0], [81.4, 14933.0], [81.5, 14941.0], [81.6, 14956.0], [81.7, 14960.0], [81.8, 14966.0], [81.9, 14970.0], [82.0, 14982.0], [82.1, 14990.0], [82.2, 14993.0], [82.3, 14995.0], [82.4, 15013.0], [82.5, 15016.0], [82.6, 15023.0], [82.7, 15031.0], [82.8, 15033.0], [82.9, 15036.0], [83.0, 15042.0], [83.1, 15049.0], [83.2, 15056.0], [83.3, 15074.0], [83.4, 15078.0], [83.5, 15088.0], [83.6, 15108.0], [83.7, 15117.0], [83.8, 15125.0], [83.9, 15133.0], [84.0, 15149.0], [84.1, 15160.0], [84.2, 15169.0], [84.3, 15184.0], [84.4, 15195.0], [84.5, 15212.0], [84.6, 15230.0], [84.7, 15246.0], [84.8, 15262.0], [84.9, 15277.0], [85.0, 15291.0], [85.1, 15311.0], [85.2, 15316.0], [85.3, 15330.0], [85.4, 15350.0], [85.5, 15372.0], [85.6, 15384.0], [85.7, 15395.0], [85.8, 15409.0], [85.9, 15417.0], [86.0, 15428.0], [86.1, 15449.0], [86.2, 15460.0], [86.3, 15465.0], [86.4, 15480.0], [86.5, 15485.0], [86.6, 15499.0], [86.7, 15516.0], [86.8, 15529.0], [86.9, 15536.0], [87.0, 15546.0], [87.1, 15559.0], [87.2, 15575.0], [87.3, 15577.0], [87.4, 15581.0], [87.5, 15602.0], [87.6, 15623.0], [87.7, 15652.0], [87.8, 15667.0], [87.9, 15669.0], [88.0, 15680.0], [88.1, 15700.0], [88.2, 15700.0], [88.3, 15711.0], [88.4, 15725.0], [88.5, 15735.0], [88.6, 15736.0], [88.7, 15751.0], [88.8, 15772.0], [88.9, 15792.0], [89.0, 15805.0], [89.1, 15810.0], [89.2, 15814.0], [89.3, 15841.0], [89.4, 15848.0], [89.5, 15865.0], [89.6, 15888.0], [89.7, 15904.0], [89.8, 15918.0], [89.9, 15927.0], [90.0, 15944.0], [90.1, 15958.0], [90.2, 15970.0], [90.3, 15986.0], [90.4, 15989.0], [90.5, 15996.0], [90.6, 16014.0], [90.7, 16035.0], [90.8, 16055.0], [90.9, 16062.0], [91.0, 16068.0], [91.1, 16078.0], [91.2, 16088.0], [91.3, 16089.0], [91.4, 16092.0], [91.5, 16099.0], [91.6, 16104.0], [91.7, 16134.0], [91.8, 16149.0], [91.9, 16157.0], [92.0, 16179.0], [92.1, 16203.0], [92.2, 16226.0], [92.3, 16235.0], [92.4, 16262.0], [92.5, 16306.0], [92.6, 16333.0], [92.7, 16350.0], [92.8, 16365.0], [92.9, 16407.0], [93.0, 16418.0], [93.1, 16437.0], [93.2, 16500.0], [93.3, 16522.0], [93.4, 16542.0], [93.5, 16579.0], [93.6, 16598.0], [93.7, 16612.0], [93.8, 16623.0], [93.9, 16649.0], [94.0, 16665.0], [94.1, 16705.0], [94.2, 16730.0], [94.3, 16759.0], [94.4, 16812.0], [94.5, 16819.0], [94.6, 16847.0], [94.7, 16878.0], [94.8, 16883.0], [94.9, 16927.0], [95.0, 16954.0], [95.1, 16980.0], [95.2, 17023.0], [95.3, 17055.0], [95.4, 17072.0], [95.5, 17102.0], [95.6, 17139.0], [95.7, 17145.0], [95.8, 17151.0], [95.9, 17174.0], [96.0, 17194.0], [96.1, 17208.0], [96.2, 17218.0], [96.3, 17246.0], [96.4, 17274.0], [96.5, 17293.0], [96.6, 17326.0], [96.7, 17333.0], [96.8, 17377.0], [96.9, 17410.0], [97.0, 17442.0], [97.1, 17463.0], [97.2, 17469.0], [97.3, 17478.0], [97.4, 17497.0], [97.5, 17555.0], [97.6, 17574.0], [97.7, 17606.0], [97.8, 17616.0], [97.9, 17630.0], [98.0, 17663.0], [98.1, 17736.0], [98.2, 17780.0], [98.3, 17843.0], [98.4, 17855.0], [98.5, 17885.0], [98.6, 17914.0], [98.7, 17922.0], [98.8, 17926.0], [98.9, 17966.0], [99.0, 17977.0], [99.1, 17982.0], [99.2, 18066.0], [99.3, 18128.0], [99.4, 18151.0], [99.5, 18181.0], [99.6, 18200.0], [99.7, 18239.0], [99.8, 18378.0], [99.9, 18547.0], [100.0, 18714.0]], "isOverall": false, "label": "AI request completed", "isController": false}], "supportsControllersDiscrimination": true, "maxX": 100.0, "title": "Response Time Percentiles"}},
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
        data: {"result": {"minY": 1.0, "minX": 0.0, "maxY": 60.0, "series": [{"data": [[0.0, 1.0], [700.0, 1.0], [1800.0, 2.0], [2000.0, 5.0], [2900.0, 2.0], [3000.0, 3.0], [3600.0, 2.0], [4000.0, 1.0], [4100.0, 3.0], [4300.0, 6.0], [4200.0, 3.0], [4400.0, 3.0], [4600.0, 1.0], [4500.0, 2.0], [4700.0, 3.0], [4800.0, 4.0], [5500.0, 4.0], [5600.0, 4.0], [5400.0, 1.0], [5700.0, 14.0], [5800.0, 11.0], [5900.0, 7.0], [6000.0, 6.0], [6200.0, 1.0], [6600.0, 2.0], [6700.0, 1.0], [6800.0, 2.0], [6900.0, 4.0], [7000.0, 9.0], [7100.0, 6.0], [7300.0, 3.0], [7200.0, 2.0], [7400.0, 7.0], [7500.0, 9.0], [7600.0, 11.0], [7900.0, 19.0], [7700.0, 2.0], [7800.0, 9.0], [8000.0, 10.0], [8100.0, 15.0], [8700.0, 25.0], [8600.0, 11.0], [8400.0, 10.0], [8500.0, 14.0], [8300.0, 3.0], [8200.0, 12.0], [8900.0, 27.0], [9000.0, 14.0], [9100.0, 22.0], [9200.0, 36.0], [8800.0, 22.0], [9300.0, 28.0], [9400.0, 22.0], [9600.0, 16.0], [9700.0, 11.0], [9500.0, 18.0], [9800.0, 9.0], [10100.0, 9.0], [9900.0, 8.0], [10200.0, 15.0], [10000.0, 6.0], [10600.0, 19.0], [10300.0, 23.0], [10400.0, 34.0], [10500.0, 17.0], [10700.0, 19.0], [11000.0, 41.0], [11100.0, 34.0], [11200.0, 26.0], [10900.0, 29.0], [10800.0, 30.0], [11500.0, 24.0], [11600.0, 37.0], [11700.0, 40.0], [11400.0, 24.0], [11300.0, 31.0], [11900.0, 24.0], [12200.0, 26.0], [12100.0, 20.0], [12000.0, 14.0], [11800.0, 31.0], [12500.0, 15.0], [12300.0, 22.0], [12400.0, 22.0], [12600.0, 25.0], [12700.0, 18.0], [13100.0, 32.0], [13300.0, 32.0], [12800.0, 28.0], [13000.0, 29.0], [13200.0, 36.0], [12900.0, 22.0], [13800.0, 39.0], [13600.0, 60.0], [13700.0, 49.0], [13400.0, 34.0], [13500.0, 45.0], [14000.0, 45.0], [14100.0, 26.0], [14300.0, 13.0], [13900.0, 43.0], [14200.0, 23.0], [14500.0, 25.0], [14400.0, 33.0], [14600.0, 28.0], [14700.0, 33.0], [14800.0, 31.0], [15000.0, 29.0], [15100.0, 20.0], [15200.0, 14.0], [15300.0, 17.0], [14900.0, 32.0], [15400.0, 21.0], [15500.0, 20.0], [15800.0, 16.0], [15700.0, 21.0], [15600.0, 14.0], [16000.0, 23.0], [16200.0, 9.0], [15900.0, 20.0], [16100.0, 13.0], [16300.0, 9.0], [16600.0, 11.0], [16800.0, 10.0], [16700.0, 7.0], [17100.0, 14.0], [17200.0, 11.0], [17400.0, 14.0], [17000.0, 7.0], [16900.0, 8.0], [16500.0, 10.0], [16400.0, 8.0], [17300.0, 7.0], [17900.0, 13.0], [17800.0, 7.0], [18100.0, 7.0], [18300.0, 2.0], [17500.0, 6.0], [18200.0, 5.0], [17600.0, 9.0], [17700.0, 4.0], [18000.0, 4.0], [18500.0, 2.0], [18700.0, 1.0]], "isOverall": false, "label": "AI request completed", "isController": false}], "supportsControllersDiscrimination": true, "granularity": 100, "maxX": 18700.0, "title": "Response Time Distribution"}},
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
        data: {"result": {"minY": 2.0, "minX": 2.0, "ticks": [[0, "Requests having \nresponse time <= 500ms"], [1, "Requests having \nresponse time > 500ms and <= 1,500ms"], [2, "Requests having \nresponse time > 1,500ms"], [3, "Requests in error"]], "maxY": 2333.0, "series": [{"data": [], "color": "#9ACD32", "isOverall": false, "label": "Requests having \nresponse time <= 500ms", "isController": false}, {"data": [], "color": "yellow", "isOverall": false, "label": "Requests having \nresponse time > 500ms and <= 1,500ms", "isController": false}, {"data": [[2.0, 2333.0]], "color": "orange", "isOverall": false, "label": "Requests having \nresponse time > 1,500ms", "isController": false}, {"data": [[3.0, 2.0]], "color": "#FF6347", "isOverall": false, "label": "Requests in error", "isController": false}], "supportsControllersDiscrimination": false, "maxX": 3.0, "title": "Synthetic Response Times Distribution"}},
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
        data: {"result": {"minY": 89.9101796407186, "minX": 1.79666688E12, "maxY": 100.0, "series": [{"data": [[1.79666688E12, 89.9101796407186], [1.79666706E12, 100.0], [1.79666694E12, 100.0], [1.79666712E12, 100.0], [1.796667E12, 100.0], [1.79666718E12, 99.92760180995474]], "isOverall": false, "label": "Guests", "isController": false}], "supportsControllersDiscrimination": false, "granularity": 60000, "maxX": 1.79666718E12, "title": "Active Threads Over Time"}},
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
        data: {"result": {"minY": 1968.0, "minX": 32.0, "maxY": 13987.0, "series": [{"data": [[32.0, 1968.0], [33.0, 1998.2], [42.0, 2990.0], [43.0, 3032.6666666666665], [52.0, 3851.0], [53.0, 3992.6666666666665], [63.0, 4417.0], [64.0, 4507.0], [65.0, 4328.0], [67.0, 4443.0], [69.0, 4433.5], [70.0, 4233.0], [71.0, 4215.0], [74.0, 4363.0], [75.0, 4374.0], [78.0, 4536.0], [80.0, 4761.5], [81.0, 4826.0], [88.0, 5549.0], [91.0, 5597.5], [92.0, 9640.5], [93.0, 5472.0], [94.0, 13987.0], [98.0, 5755.0], [99.0, 13936.0], [100.0, 12500.06044678054]], "isOverall": false, "label": "AI request completed", "isController": false}, {"data": [[99.27152034261229, 12330.02269807279]], "isOverall": false, "label": "AI request completed-Aggregated", "isController": false}], "supportsControllersDiscrimination": true, "maxX": 100.0, "title": "Time VS Threads"}},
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
        data : {"result": {"minY": 0.0, "minX": 1.79666688E12, "maxY": 4.9E-324, "series": [{"data": [[1.79666688E12, 0.0], [1.79666706E12, 0.0], [1.79666694E12, 0.0], [1.79666712E12, 0.0], [1.796667E12, 0.0], [1.79666718E12, 0.0]], "isOverall": false, "label": "Bytes received per second", "isController": false}, {"data": [[1.79666688E12, 0.0], [1.79666706E12, 0.0], [1.79666694E12, 0.0], [1.79666712E12, 0.0], [1.796667E12, 0.0], [1.79666718E12, 0.0]], "isOverall": false, "label": "Bytes sent per second", "isController": false}], "supportsControllersDiscrimination": false, "granularity": 60000, "maxX": 1.79666718E12, "title": "Bytes Throughput Over Time"}},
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
        data: {"result": {"minY": 6974.143712574851, "minX": 1.79666688E12, "maxY": 15664.171945701364, "series": [{"data": [[1.79666688E12, 6974.143712574851], [1.79666706E12, 12560.012931034486], [1.79666694E12, 10490.651815181509], [1.79666712E12, 14209.445497630333], [1.796667E12, 13148.509890109897], [1.79666718E12, 15664.171945701364]], "isOverall": false, "label": "AI request completed", "isController": false}], "supportsControllersDiscrimination": true, "granularity": 60000, "maxX": 1.79666718E12, "title": "Response Time Over Time"}},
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
        data: {"result": {"minY": 0.0, "minX": 1.79666688E12, "maxY": 4.9E-324, "series": [{"data": [[1.79666688E12, 0.0], [1.79666706E12, 0.0], [1.79666694E12, 0.0], [1.79666712E12, 0.0], [1.796667E12, 0.0], [1.79666718E12, 0.0]], "isOverall": false, "label": "AI request completed", "isController": false}], "supportsControllersDiscrimination": true, "granularity": 60000, "maxX": 1.79666718E12, "title": "Latencies Over Time"}},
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
        data: {"result": {"minY": 0.0, "minX": 1.79666688E12, "maxY": 4.9E-324, "series": [{"data": [[1.79666688E12, 0.0], [1.79666706E12, 0.0], [1.79666694E12, 0.0], [1.79666712E12, 0.0], [1.796667E12, 0.0], [1.79666718E12, 0.0]], "isOverall": false, "label": "AI request completed", "isController": false}], "supportsControllersDiscrimination": true, "granularity": 60000, "maxX": 1.79666718E12, "title": "Connect Time Over Time"}},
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
        data: {"result": {"minY": 1804.0, "minX": 1.79666688E12, "maxY": 18714.0, "series": [{"data": [[1.79666688E12, 14021.0], [1.79666706E12, 16158.0], [1.79666694E12, 18547.0], [1.79666712E12, 17939.0], [1.796667E12, 17589.0], [1.79666718E12, 18714.0]], "isOverall": false, "label": "Max", "isController": false}, {"data": [[1.79666688E12, 1804.0], [1.79666706E12, 9885.0], [1.79666694E12, 7335.0], [1.79666712E12, 11870.0], [1.796667E12, 9508.0], [1.79666718E12, 12722.0]], "isOverall": false, "label": "Min", "isController": false}, {"data": [[1.79666688E12, 11715.400000000001], [1.79666706E12, 14717.5], [1.79666694E12, 15470.900000000001], [1.79666712E12, 16101.1], [1.796667E12, 15487.6], [1.79666718E12, 17900.0]], "isOverall": false, "label": "90th percentile", "isController": false}, {"data": [[1.79666688E12, 14006.72], [1.79666706E12, 15988.2], [1.79666694E12, 18164.95], [1.79666712E12, 17441.109999999997], [1.796667E12, 17281.2], [1.79666718E12, 18522.200000000004]], "isOverall": false, "label": "99th percentile", "isController": false}, {"data": [[1.79666688E12, 6042.0], [1.79666706E12, 12144.5], [1.79666694E12, 9545.0], [1.79666712E12, 13786.5], [1.796667E12, 13399.0], [1.79666718E12, 15559.0]], "isOverall": false, "label": "Median", "isController": false}, {"data": [[1.79666688E12, 13255.4], [1.79666706E12, 14990.5], [1.79666694E12, 16920.949999999997], [1.79666712E12, 16595.0], [1.796667E12, 15922.199999999999], [1.79666718E12, 18037.0]], "isOverall": false, "label": "95th percentile", "isController": false}], "supportsControllersDiscrimination": false, "granularity": 60000, "maxX": 1.79666718E12, "title": "Response Time Percentiles Over Time (successful requests only)"}},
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
    data: {"result": {"minY": 408.0, "minX": 1.0, "maxY": 14920.0, "series": [{"data": [[8.0, 13609.0], [2.0, 13578.0], [9.0, 13631.5], [10.0, 13367.5], [11.0, 12073.5], [3.0, 13298.0], [12.0, 11253.0], [13.0, 11307.5], [14.0, 9137.0], [15.0, 11040.0], [4.0, 13560.5], [1.0, 13426.0], [16.0, 11044.0], [17.0, 9408.0], [18.0, 11300.0], [19.0, 14920.0], [5.0, 13740.0], [6.0, 12889.0], [7.0, 13698.0]], "isOverall": false, "label": "Successes", "isController": false}, {"data": [[11.0, 408.0]], "isOverall": false, "label": "Failures", "isController": false}], "supportsControllersDiscrimination": false, "granularity": 1000, "maxX": 19.0, "title": "Response Time Vs Request"}},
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
    data: {"result": {"minY": 0.0, "minX": 1.0, "maxY": 4.9E-324, "series": [{"data": [[8.0, 0.0], [2.0, 0.0], [9.0, 0.0], [10.0, 0.0], [11.0, 0.0], [3.0, 0.0], [12.0, 0.0], [13.0, 0.0], [14.0, 0.0], [15.0, 0.0], [4.0, 0.0], [1.0, 0.0], [16.0, 0.0], [17.0, 0.0], [18.0, 0.0], [19.0, 0.0], [5.0, 0.0], [6.0, 0.0], [7.0, 0.0]], "isOverall": false, "label": "Successes", "isController": false}, {"data": [[11.0, 0.0]], "isOverall": false, "label": "Failures", "isController": false}], "supportsControllersDiscrimination": false, "granularity": 1000, "maxX": 19.0, "title": "Latencies Vs Request"}},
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
        data: {"result": {"minY": 2.0166666666666666, "minX": 1.79666688E12, "maxY": 10.1, "series": [{"data": [[1.79666688E12, 4.45], [1.79666706E12, 7.733333333333333], [1.79666694E12, 10.1], [1.79666712E12, 7.033333333333333], [1.796667E12, 7.583333333333333], [1.79666718E12, 2.0166666666666666]], "isOverall": false, "label": "hitsPerSecond", "isController": false}], "supportsControllersDiscrimination": false, "granularity": 60000, "maxX": 1.79666718E12, "title": "Hits Per Second"}},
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
        data: {"result": {"minY": 0.03333333333333333, "minX": 1.79666688E12, "maxY": 10.1, "series": [{"data": [[1.79666688E12, 2.783333333333333], [1.79666706E12, 7.733333333333333], [1.79666694E12, 10.1], [1.79666712E12, 7.033333333333333], [1.796667E12, 7.583333333333333], [1.79666718E12, 3.65]], "isOverall": false, "label": "200", "isController": false}, {"data": [[1.79666718E12, 0.03333333333333333]], "isOverall": false, "label": "500", "isController": false}], "supportsControllersDiscrimination": false, "granularity": 60000, "maxX": 1.79666718E12, "title": "Codes Per Second"}},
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
        data: {"result": {"minY": 0.03333333333333333, "minX": 1.79666688E12, "maxY": 10.1, "series": [{"data": [[1.79666688E12, 2.783333333333333], [1.79666706E12, 7.733333333333333], [1.79666694E12, 10.1], [1.79666712E12, 7.033333333333333], [1.796667E12, 7.583333333333333], [1.79666718E12, 3.65]], "isOverall": false, "label": "AI request completed-success", "isController": false}, {"data": [[1.79666718E12, 0.03333333333333333]], "isOverall": false, "label": "AI request completed-failure", "isController": false}], "supportsControllersDiscrimination": true, "granularity": 60000, "maxX": 1.79666718E12, "title": "Transactions Per Second"}},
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
        data: {"result": {"minY": 0.03333333333333333, "minX": 1.79666688E12, "maxY": 10.1, "series": [{"data": [[1.79666688E12, 2.783333333333333], [1.79666706E12, 7.733333333333333], [1.79666694E12, 10.1], [1.79666712E12, 7.033333333333333], [1.796667E12, 7.583333333333333], [1.79666718E12, 3.65]], "isOverall": false, "label": "Transaction-success", "isController": false}, {"data": [[1.79666718E12, 0.03333333333333333]], "isOverall": false, "label": "Transaction-failure", "isController": false}], "supportsControllersDiscrimination": true, "granularity": 60000, "maxX": 1.79666718E12, "title": "Total Transactions Per Second"}},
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

