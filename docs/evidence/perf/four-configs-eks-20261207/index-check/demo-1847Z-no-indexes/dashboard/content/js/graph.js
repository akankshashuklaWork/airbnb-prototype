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
        data: {"result": {"minY": 23.0, "minX": 0.0, "maxY": 41850.0, "series": [{"data": [[0.0, 23.0], [0.1, 23.0], [0.2, 23.0], [0.3, 1714.0], [0.4, 1714.0], [0.5, 1714.0], [0.6, 2955.0], [0.7, 2955.0], [0.8, 2955.0], [0.9, 3022.0], [1.0, 3022.0], [1.1, 3024.0], [1.2, 3024.0], [1.3, 3024.0], [1.4, 3930.0], [1.5, 3930.0], [1.6, 3930.0], [1.7, 4534.0], [1.8, 4534.0], [1.9, 5647.0], [2.0, 5647.0], [2.1, 5647.0], [2.2, 6124.0], [2.3, 6124.0], [2.4, 6124.0], [2.5, 6265.0], [2.6, 6265.0], [2.7, 7890.0], [2.8, 7890.0], [2.9, 7890.0], [3.0, 9956.0], [3.1, 9956.0], [3.2, 9956.0], [3.3, 10036.0], [3.4, 10036.0], [3.5, 10125.0], [3.6, 10125.0], [3.7, 10125.0], [3.8, 10512.0], [3.9, 10512.0], [4.0, 10512.0], [4.1, 11745.0], [4.2, 11745.0], [4.3, 12065.0], [4.4, 12065.0], [4.5, 12065.0], [4.6, 12114.0], [4.7, 12114.0], [4.8, 12114.0], [4.9, 13488.0], [5.0, 13488.0], [5.1, 13807.0], [5.2, 13807.0], [5.3, 13807.0], [5.4, 13939.0], [5.5, 13939.0], [5.6, 13939.0], [5.7, 14117.0], [5.8, 14117.0], [5.9, 15356.0], [6.0, 15356.0], [6.1, 15356.0], [6.2, 15546.0], [6.3, 15546.0], [6.4, 15546.0], [6.5, 16032.0], [6.6, 16032.0], [6.7, 16032.0], [6.8, 16499.0], [6.9, 16499.0], [7.0, 16784.0], [7.1, 16784.0], [7.2, 16784.0], [7.3, 16950.0], [7.4, 16950.0], [7.5, 16950.0], [7.6, 17035.0], [7.7, 17035.0], [7.8, 17596.0], [7.9, 17596.0], [8.0, 17596.0], [8.1, 18451.0], [8.2, 18451.0], [8.3, 18451.0], [8.4, 18477.0], [8.5, 18477.0], [8.6, 19030.0], [8.7, 19030.0], [8.8, 19030.0], [8.9, 20262.0], [9.0, 20262.0], [9.1, 20262.0], [9.2, 20553.0], [9.3, 20553.0], [9.4, 20908.0], [9.5, 20908.0], [9.6, 20908.0], [9.7, 21199.0], [9.8, 21199.0], [9.9, 21199.0], [10.0, 21292.0], [10.1, 21292.0], [10.2, 21567.0], [10.3, 21567.0], [10.4, 21567.0], [10.5, 21762.0], [10.6, 21762.0], [10.7, 21762.0], [10.8, 21764.0], [10.9, 21764.0], [11.0, 21786.0], [11.1, 21786.0], [11.2, 21786.0], [11.3, 22328.0], [11.4, 22328.0], [11.5, 22328.0], [11.6, 22658.0], [11.7, 22658.0], [11.8, 22758.0], [11.9, 22758.0], [12.0, 22758.0], [12.1, 22862.0], [12.2, 22862.0], [12.3, 22862.0], [12.4, 23346.0], [12.5, 23346.0], [12.6, 23346.0], [12.7, 23411.0], [12.8, 23411.0], [12.9, 23432.0], [13.0, 23432.0], [13.1, 23432.0], [13.2, 23457.0], [13.3, 23457.0], [13.4, 23457.0], [13.5, 23529.0], [13.6, 23529.0], [13.7, 23657.0], [13.8, 23657.0], [13.9, 23657.0], [14.0, 23688.0], [14.1, 23688.0], [14.2, 23688.0], [14.3, 23703.0], [14.4, 23703.0], [14.5, 23749.0], [14.6, 23749.0], [14.7, 23749.0], [14.8, 23819.0], [14.9, 23819.0], [15.0, 23819.0], [15.1, 23843.0], [15.2, 23843.0], [15.3, 23883.0], [15.4, 23883.0], [15.5, 23883.0], [15.6, 23961.0], [15.7, 23961.0], [15.8, 23961.0], [15.9, 23984.0], [16.0, 23984.0], [16.1, 23996.0], [16.2, 23996.0], [16.3, 23996.0], [16.4, 24003.0], [16.5, 24003.0], [16.6, 24003.0], [16.7, 24007.0], [16.8, 24007.0], [16.9, 24155.0], [17.0, 24155.0], [17.1, 24155.0], [17.2, 24182.0], [17.3, 24182.0], [17.4, 24182.0], [17.5, 24197.0], [17.6, 24197.0], [17.7, 24209.0], [17.8, 24209.0], [17.9, 24209.0], [18.0, 24234.0], [18.1, 24234.0], [18.2, 24234.0], [18.3, 24296.0], [18.4, 24296.0], [18.5, 24380.0], [18.6, 24380.0], [18.7, 24380.0], [18.8, 24486.0], [18.9, 24486.0], [19.0, 24486.0], [19.1, 24510.0], [19.2, 24510.0], [19.3, 24510.0], [19.4, 24530.0], [19.5, 24530.0], [19.6, 24596.0], [19.7, 24596.0], [19.8, 24596.0], [19.9, 24692.0], [20.0, 24692.0], [20.1, 24692.0], [20.2, 24695.0], [20.3, 24695.0], [20.4, 24701.0], [20.5, 24701.0], [20.6, 24701.0], [20.7, 24721.0], [20.8, 24721.0], [20.9, 24721.0], [21.0, 24739.0], [21.1, 24739.0], [21.2, 24742.0], [21.3, 24742.0], [21.4, 24742.0], [21.5, 24743.0], [21.6, 24743.0], [21.7, 24743.0], [21.8, 24799.0], [21.9, 24799.0], [22.0, 24813.0], [22.1, 24813.0], [22.2, 24813.0], [22.3, 24816.0], [22.4, 24816.0], [22.5, 24816.0], [22.6, 24819.0], [22.7, 24819.0], [22.8, 24838.0], [22.9, 24838.0], [23.0, 24838.0], [23.1, 24844.0], [23.2, 24844.0], [23.3, 24844.0], [23.4, 24869.0], [23.5, 24869.0], [23.6, 24870.0], [23.7, 24870.0], [23.8, 24870.0], [23.9, 24877.0], [24.0, 24877.0], [24.1, 24877.0], [24.2, 24877.0], [24.3, 24877.0], [24.4, 24897.0], [24.5, 24897.0], [24.6, 24897.0], [24.7, 24903.0], [24.8, 24903.0], [24.9, 24903.0], [25.0, 24904.0], [25.1, 24904.0], [25.2, 24904.0], [25.3, 24919.0], [25.4, 24919.0], [25.5, 24928.0], [25.6, 24928.0], [25.7, 24928.0], [25.8, 24930.0], [25.9, 24930.0], [26.0, 24930.0], [26.1, 24931.0], [26.2, 24931.0], [26.3, 24932.0], [26.4, 24932.0], [26.5, 24932.0], [26.6, 24944.0], [26.7, 24944.0], [26.8, 24944.0], [26.9, 24962.0], [27.0, 24962.0], [27.1, 24964.0], [27.2, 24964.0], [27.3, 24964.0], [27.4, 24982.0], [27.5, 24982.0], [27.6, 24982.0], [27.7, 25023.0], [27.8, 25023.0], [27.9, 25044.0], [28.0, 25044.0], [28.1, 25044.0], [28.2, 25074.0], [28.3, 25074.0], [28.4, 25074.0], [28.5, 25085.0], [28.6, 25085.0], [28.7, 25092.0], [28.8, 25092.0], [28.9, 25092.0], [29.0, 25093.0], [29.1, 25093.0], [29.2, 25093.0], [29.3, 25095.0], [29.4, 25095.0], [29.5, 25103.0], [29.6, 25103.0], [29.7, 25103.0], [29.8, 25112.0], [29.9, 25112.0], [30.0, 25112.0], [30.1, 25114.0], [30.2, 25114.0], [30.3, 25128.0], [30.4, 25128.0], [30.5, 25128.0], [30.6, 25162.0], [30.7, 25162.0], [30.8, 25162.0], [30.9, 25185.0], [31.0, 25185.0], [31.1, 25185.0], [31.2, 25185.0], [31.3, 25185.0], [31.4, 25188.0], [31.5, 25188.0], [31.6, 25188.0], [31.7, 25189.0], [31.8, 25189.0], [31.9, 25189.0], [32.0, 25190.0], [32.1, 25190.0], [32.2, 25200.0], [32.3, 25200.0], [32.4, 25200.0], [32.5, 25201.0], [32.6, 25201.0], [32.7, 25201.0], [32.8, 25204.0], [32.9, 25204.0], [33.0, 25206.0], [33.1, 25206.0], [33.2, 25206.0], [33.3, 25209.0], [33.4, 25209.0], [33.5, 25209.0], [33.6, 25209.0], [33.7, 25209.0], [33.8, 25243.0], [33.9, 25243.0], [34.0, 25243.0], [34.1, 25266.0], [34.2, 25266.0], [34.3, 25266.0], [34.4, 25283.0], [34.5, 25283.0], [34.6, 25295.0], [34.7, 25295.0], [34.8, 25295.0], [34.9, 25305.0], [35.0, 25305.0], [35.1, 25305.0], [35.2, 25310.0], [35.3, 25310.0], [35.4, 25313.0], [35.5, 25313.0], [35.6, 25313.0], [35.7, 25321.0], [35.8, 25321.0], [35.9, 25321.0], [36.0, 25334.0], [36.1, 25334.0], [36.2, 25338.0], [36.3, 25338.0], [36.4, 25338.0], [36.5, 25346.0], [36.6, 25346.0], [36.7, 25346.0], [36.8, 25357.0], [36.9, 25357.0], [37.0, 25361.0], [37.1, 25361.0], [37.2, 25361.0], [37.3, 25373.0], [37.4, 25373.0], [37.5, 25373.0], [37.6, 25384.0], [37.7, 25384.0], [37.8, 25384.0], [37.9, 25386.0], [38.0, 25386.0], [38.1, 25399.0], [38.2, 25399.0], [38.3, 25399.0], [38.4, 25401.0], [38.5, 25401.0], [38.6, 25401.0], [38.7, 25405.0], [38.8, 25405.0], [38.9, 25413.0], [39.0, 25413.0], [39.1, 25413.0], [39.2, 25449.0], [39.3, 25449.0], [39.4, 25449.0], [39.5, 25453.0], [39.6, 25453.0], [39.7, 25468.0], [39.8, 25468.0], [39.9, 25468.0], [40.0, 25471.0], [40.1, 25471.0], [40.2, 25471.0], [40.3, 25473.0], [40.4, 25473.0], [40.5, 25479.0], [40.6, 25479.0], [40.7, 25479.0], [40.8, 25483.0], [40.9, 25483.0], [41.0, 25483.0], [41.1, 25524.0], [41.2, 25524.0], [41.3, 25536.0], [41.4, 25536.0], [41.5, 25536.0], [41.6, 25542.0], [41.7, 25542.0], [41.8, 25542.0], [41.9, 25546.0], [42.0, 25546.0], [42.1, 25573.0], [42.2, 25573.0], [42.3, 25573.0], [42.4, 25577.0], [42.5, 25577.0], [42.6, 25577.0], [42.7, 25588.0], [42.8, 25588.0], [42.9, 25604.0], [43.0, 25604.0], [43.1, 25604.0], [43.2, 25611.0], [43.3, 25611.0], [43.4, 25611.0], [43.5, 25613.0], [43.6, 25613.0], [43.7, 25615.0], [43.8, 25615.0], [43.9, 25615.0], [44.0, 25676.0], [44.1, 25676.0], [44.2, 25676.0], [44.3, 25677.0], [44.4, 25677.0], [44.5, 25677.0], [44.6, 25683.0], [44.7, 25683.0], [44.8, 25700.0], [44.9, 25700.0], [45.0, 25700.0], [45.1, 25744.0], [45.2, 25744.0], [45.3, 25744.0], [45.4, 25750.0], [45.5, 25750.0], [45.6, 25755.0], [45.7, 25755.0], [45.8, 25755.0], [45.9, 25769.0], [46.0, 25769.0], [46.1, 25769.0], [46.2, 25783.0], [46.3, 25783.0], [46.4, 25812.0], [46.5, 25812.0], [46.6, 25812.0], [46.7, 25836.0], [46.8, 25836.0], [46.9, 25836.0], [47.0, 25838.0], [47.1, 25838.0], [47.2, 25911.0], [47.3, 25911.0], [47.4, 25911.0], [47.5, 25916.0], [47.6, 25916.0], [47.7, 25916.0], [47.8, 25941.0], [47.9, 25941.0], [48.0, 25947.0], [48.1, 25947.0], [48.2, 25947.0], [48.3, 25948.0], [48.4, 25948.0], [48.5, 25948.0], [48.6, 25949.0], [48.7, 25949.0], [48.8, 25960.0], [48.9, 25960.0], [49.0, 25960.0], [49.1, 25973.0], [49.2, 25973.0], [49.3, 25973.0], [49.4, 25988.0], [49.5, 25988.0], [49.6, 26044.0], [49.7, 26044.0], [49.8, 26044.0], [49.9, 26071.0], [50.0, 26071.0], [50.1, 26071.0], [50.2, 26107.0], [50.3, 26107.0], [50.4, 26107.0], [50.5, 26118.0], [50.6, 26118.0], [50.7, 26144.0], [50.8, 26144.0], [50.9, 26144.0], [51.0, 26146.0], [51.1, 26146.0], [51.2, 26146.0], [51.3, 26216.0], [51.4, 26216.0], [51.5, 26257.0], [51.6, 26257.0], [51.7, 26257.0], [51.8, 26268.0], [51.9, 26268.0], [52.0, 26268.0], [52.1, 26274.0], [52.2, 26274.0], [52.3, 26321.0], [52.4, 26321.0], [52.5, 26321.0], [52.6, 26329.0], [52.7, 26329.0], [52.8, 26329.0], [52.9, 26339.0], [53.0, 26339.0], [53.1, 26372.0], [53.2, 26372.0], [53.3, 26372.0], [53.4, 26385.0], [53.5, 26385.0], [53.6, 26385.0], [53.7, 26484.0], [53.8, 26484.0], [53.9, 26519.0], [54.0, 26519.0], [54.1, 26519.0], [54.2, 26523.0], [54.3, 26523.0], [54.4, 26523.0], [54.5, 26605.0], [54.6, 26605.0], [54.7, 26623.0], [54.8, 26623.0], [54.9, 26623.0], [55.0, 26656.0], [55.1, 26656.0], [55.2, 26656.0], [55.3, 26745.0], [55.4, 26745.0], [55.5, 26977.0], [55.6, 26977.0], [55.7, 26977.0], [55.8, 27042.0], [55.9, 27042.0], [56.0, 27042.0], [56.1, 27298.0], [56.2, 27298.0], [56.3, 27298.0], [56.4, 27323.0], [56.5, 27323.0], [56.6, 27325.0], [56.7, 27325.0], [56.8, 27325.0], [56.9, 27357.0], [57.0, 27357.0], [57.1, 27357.0], [57.2, 27423.0], [57.3, 27423.0], [57.4, 27465.0], [57.5, 27465.0], [57.6, 27465.0], [57.7, 27501.0], [57.8, 27501.0], [57.9, 27501.0], [58.0, 27506.0], [58.1, 27506.0], [58.2, 27553.0], [58.3, 27553.0], [58.4, 27553.0], [58.5, 27611.0], [58.6, 27611.0], [58.7, 27611.0], [58.8, 27640.0], [58.9, 27640.0], [59.0, 27644.0], [59.1, 27644.0], [59.2, 27644.0], [59.3, 27677.0], [59.4, 27677.0], [59.5, 27677.0], [59.6, 27694.0], [59.7, 27694.0], [59.8, 27703.0], [59.9, 27703.0], [60.0, 27703.0], [60.1, 27729.0], [60.2, 27729.0], [60.3, 27729.0], [60.4, 28043.0], [60.5, 28043.0], [60.6, 28174.0], [60.7, 28174.0], [60.8, 28174.0], [60.9, 28195.0], [61.0, 28195.0], [61.1, 28195.0], [61.2, 28357.0], [61.3, 28357.0], [61.4, 28741.0], [61.5, 28741.0], [61.6, 28741.0], [61.7, 28889.0], [61.8, 28889.0], [61.9, 28889.0], [62.0, 28944.0], [62.1, 28944.0], [62.2, 29006.0], [62.3, 29006.0], [62.4, 29006.0], [62.5, 29209.0], [62.6, 29209.0], [62.7, 29209.0], [62.8, 29220.0], [62.9, 29220.0], [63.0, 29220.0], [63.1, 29391.0], [63.2, 29391.0], [63.3, 29464.0], [63.4, 29464.0], [63.5, 29464.0], [63.6, 29568.0], [63.7, 29568.0], [63.8, 29568.0], [63.9, 29762.0], [64.0, 29762.0], [64.1, 29768.0], [64.2, 29768.0], [64.3, 29768.0], [64.4, 29874.0], [64.5, 29874.0], [64.6, 29874.0], [64.7, 29972.0], [64.8, 29972.0], [64.9, 30018.0], [65.0, 30018.0], [65.1, 30018.0], [65.2, 30020.0], [65.3, 30020.0], [65.4, 30020.0], [65.5, 30108.0], [65.6, 30108.0], [65.7, 30109.0], [65.8, 30109.0], [65.9, 30109.0], [66.0, 30126.0], [66.1, 30126.0], [66.2, 30126.0], [66.3, 30126.0], [66.4, 30126.0], [66.5, 30152.0], [66.6, 30152.0], [66.7, 30152.0], [66.8, 30160.0], [66.9, 30160.0], [67.0, 30160.0], [67.1, 30230.0], [67.2, 30230.0], [67.3, 30523.0], [67.4, 30523.0], [67.5, 30523.0], [67.6, 30581.0], [67.7, 30581.0], [67.8, 30581.0], [67.9, 30624.0], [68.0, 30624.0], [68.1, 30656.0], [68.2, 30656.0], [68.3, 30656.0], [68.4, 30707.0], [68.5, 30707.0], [68.6, 30707.0], [68.7, 30916.0], [68.8, 30916.0], [68.9, 30916.0], [69.0, 30978.0], [69.1, 30978.0], [69.2, 31052.0], [69.3, 31052.0], [69.4, 31052.0], [69.5, 31070.0], [69.6, 31070.0], [69.7, 31070.0], [69.8, 31121.0], [69.9, 31121.0], [70.0, 31269.0], [70.1, 31269.0], [70.2, 31269.0], [70.3, 31278.0], [70.4, 31278.0], [70.5, 31278.0], [70.6, 31329.0], [70.7, 31329.0], [70.8, 31348.0], [70.9, 31348.0], [71.0, 31348.0], [71.1, 31446.0], [71.2, 31446.0], [71.3, 31446.0], [71.4, 31515.0], [71.5, 31515.0], [71.6, 31717.0], [71.7, 31717.0], [71.8, 31717.0], [71.9, 31782.0], [72.0, 31782.0], [72.1, 31782.0], [72.2, 31784.0], [72.3, 31784.0], [72.4, 31830.0], [72.5, 31830.0], [72.6, 31830.0], [72.7, 32107.0], [72.8, 32107.0], [72.9, 32107.0], [73.0, 32267.0], [73.1, 32267.0], [73.2, 32409.0], [73.3, 32409.0], [73.4, 32409.0], [73.5, 32414.0], [73.6, 32414.0], [73.7, 32414.0], [73.8, 32463.0], [73.9, 32463.0], [74.0, 32487.0], [74.1, 32487.0], [74.2, 32487.0], [74.3, 32550.0], [74.4, 32550.0], [74.5, 32550.0], [74.6, 32596.0], [74.7, 32596.0], [74.8, 32633.0], [74.9, 32633.0], [75.0, 32633.0], [75.1, 32701.0], [75.2, 32701.0], [75.3, 32701.0], [75.4, 32747.0], [75.5, 32747.0], [75.6, 32747.0], [75.7, 32816.0], [75.8, 32816.0], [75.9, 32977.0], [76.0, 32977.0], [76.1, 32977.0], [76.2, 33018.0], [76.3, 33018.0], [76.4, 33018.0], [76.5, 33119.0], [76.6, 33119.0], [76.7, 33125.0], [76.8, 33125.0], [76.9, 33125.0], [77.0, 33295.0], [77.1, 33295.0], [77.2, 33295.0], [77.3, 33309.0], [77.4, 33309.0], [77.5, 33342.0], [77.6, 33342.0], [77.7, 33342.0], [77.8, 33408.0], [77.9, 33408.0], [78.0, 33408.0], [78.1, 33529.0], [78.2, 33529.0], [78.3, 33543.0], [78.4, 33543.0], [78.5, 33543.0], [78.6, 33644.0], [78.7, 33644.0], [78.8, 33644.0], [78.9, 33744.0], [79.0, 33744.0], [79.1, 33852.0], [79.2, 33852.0], [79.3, 33852.0], [79.4, 34222.0], [79.5, 34222.0], [79.6, 34222.0], [79.7, 34296.0], [79.8, 34296.0], [79.9, 34311.0], [80.0, 34311.0], [80.1, 34311.0], [80.2, 34358.0], [80.3, 34358.0], [80.4, 34358.0], [80.5, 34387.0], [80.6, 34387.0], [80.7, 34489.0], [80.8, 34489.0], [80.9, 34489.0], [81.0, 34635.0], [81.1, 34635.0], [81.2, 34635.0], [81.3, 34695.0], [81.4, 34695.0], [81.5, 34695.0], [81.6, 34712.0], [81.7, 34712.0], [81.8, 34838.0], [81.9, 34838.0], [82.0, 34838.0], [82.1, 34897.0], [82.2, 34897.0], [82.3, 34897.0], [82.4, 34973.0], [82.5, 34973.0], [82.6, 34975.0], [82.7, 34975.0], [82.8, 34975.0], [82.9, 35004.0], [83.0, 35004.0], [83.1, 35004.0], [83.2, 35024.0], [83.3, 35024.0], [83.4, 35034.0], [83.5, 35034.0], [83.6, 35034.0], [83.7, 35256.0], [83.8, 35256.0], [83.9, 35256.0], [84.0, 35282.0], [84.1, 35282.0], [84.2, 35343.0], [84.3, 35343.0], [84.4, 35343.0], [84.5, 35409.0], [84.6, 35409.0], [84.7, 35409.0], [84.8, 35528.0], [84.9, 35528.0], [85.0, 35578.0], [85.1, 35578.0], [85.2, 35578.0], [85.3, 35659.0], [85.4, 35659.0], [85.5, 35659.0], [85.6, 35661.0], [85.7, 35661.0], [85.8, 35666.0], [85.9, 35666.0], [86.0, 35666.0], [86.1, 35798.0], [86.2, 35798.0], [86.3, 35798.0], [86.4, 35830.0], [86.5, 35830.0], [86.6, 35838.0], [86.7, 35838.0], [86.8, 35838.0], [86.9, 35885.0], [87.0, 35885.0], [87.1, 35885.0], [87.2, 35951.0], [87.3, 35951.0], [87.4, 36118.0], [87.5, 36118.0], [87.6, 36118.0], [87.7, 36260.0], [87.8, 36260.0], [87.9, 36260.0], [88.0, 36414.0], [88.1, 36414.0], [88.2, 36414.0], [88.3, 36485.0], [88.4, 36485.0], [88.5, 36488.0], [88.6, 36488.0], [88.7, 36488.0], [88.8, 36823.0], [88.9, 36823.0], [89.0, 36823.0], [89.1, 36837.0], [89.2, 36837.0], [89.3, 36891.0], [89.4, 36891.0], [89.5, 36891.0], [89.6, 36907.0], [89.7, 36907.0], [89.8, 36907.0], [89.9, 37154.0], [90.0, 37154.0], [90.1, 37253.0], [90.2, 37253.0], [90.3, 37253.0], [90.4, 37392.0], [90.5, 37392.0], [90.6, 37392.0], [90.7, 37412.0], [90.8, 37412.0], [90.9, 37603.0], [91.0, 37603.0], [91.1, 37603.0], [91.2, 37651.0], [91.3, 37651.0], [91.4, 37651.0], [91.5, 37847.0], [91.6, 37847.0], [91.7, 38131.0], [91.8, 38131.0], [91.9, 38131.0], [92.0, 38135.0], [92.1, 38135.0], [92.2, 38135.0], [92.3, 38154.0], [92.4, 38154.0], [92.5, 38231.0], [92.6, 38231.0], [92.7, 38231.0], [92.8, 38278.0], [92.9, 38278.0], [93.0, 38278.0], [93.1, 38366.0], [93.2, 38366.0], [93.3, 39298.0], [93.4, 39298.0], [93.5, 39298.0], [93.6, 39333.0], [93.7, 39333.0], [93.8, 39333.0], [93.9, 39334.0], [94.0, 39334.0], [94.1, 39334.0], [94.2, 39545.0], [94.3, 39545.0], [94.4, 39661.0], [94.5, 39661.0], [94.6, 39661.0], [94.7, 39688.0], [94.8, 39688.0], [94.9, 39688.0], [95.0, 39710.0], [95.1, 39710.0], [95.2, 39802.0], [95.3, 39802.0], [95.4, 39802.0], [95.5, 39827.0], [95.6, 39827.0], [95.7, 39827.0], [95.8, 39880.0], [95.9, 39880.0], [96.0, 39977.0], [96.1, 39977.0], [96.2, 39977.0], [96.3, 40317.0], [96.4, 40317.0], [96.5, 40317.0], [96.6, 40534.0], [96.7, 40534.0], [96.8, 40642.0], [96.9, 40642.0], [97.0, 40642.0], [97.1, 40840.0], [97.2, 40840.0], [97.3, 40840.0], [97.4, 40996.0], [97.5, 40996.0], [97.6, 41096.0], [97.7, 41096.0], [97.8, 41096.0], [97.9, 41118.0], [98.0, 41118.0], [98.1, 41118.0], [98.2, 41165.0], [98.3, 41165.0], [98.4, 41225.0], [98.5, 41225.0], [98.6, 41225.0], [98.7, 41344.0], [98.8, 41344.0], [98.9, 41344.0], [99.0, 41432.0], [99.1, 41432.0], [99.2, 41477.0], [99.3, 41477.0], [99.4, 41477.0], [99.5, 41719.0], [99.6, 41719.0], [99.7, 41719.0], [99.8, 41850.0], [99.9, 41850.0], [100.0, 41850.0]], "isOverall": false, "label": "AI request completed", "isController": false}], "supportsControllersDiscrimination": true, "maxX": 100.0, "title": "Response Time Percentiles"}},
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
        data: {"result": {"minY": 1.0, "minX": 0.0, "maxY": 13.0, "series": [{"data": [[0.0, 1.0], [33500.0, 2.0], [33300.0, 2.0], [34700.0, 1.0], [34300.0, 3.0], [33700.0, 1.0], [33100.0, 2.0], [32900.0, 1.0], [36100.0, 1.0], [35300.0, 1.0], [35500.0, 2.0], [35700.0, 1.0], [34900.0, 2.0], [35900.0, 1.0], [37100.0, 1.0], [38100.0, 3.0], [38300.0, 1.0], [37300.0, 1.0], [36900.0, 1.0], [40300.0, 1.0], [40500.0, 1.0], [40900.0, 1.0], [39900.0, 1.0], [39500.0, 1.0], [39700.0, 1.0], [39300.0, 2.0], [41300.0, 1.0], [41700.0, 1.0], [41100.0, 2.0], [1700.0, 1.0], [2900.0, 1.0], [3000.0, 2.0], [3900.0, 1.0], [4500.0, 1.0], [5600.0, 1.0], [6100.0, 1.0], [6200.0, 1.0], [7800.0, 1.0], [10000.0, 1.0], [9900.0, 1.0], [10100.0, 1.0], [10500.0, 1.0], [11700.0, 1.0], [12000.0, 1.0], [12100.0, 1.0], [13400.0, 1.0], [13800.0, 1.0], [13900.0, 1.0], [14100.0, 1.0], [15300.0, 1.0], [15500.0, 1.0], [16000.0, 1.0], [16400.0, 1.0], [16700.0, 1.0], [17000.0, 1.0], [16900.0, 1.0], [17500.0, 1.0], [18400.0, 2.0], [19000.0, 1.0], [20200.0, 1.0], [20500.0, 1.0], [21100.0, 1.0], [21200.0, 1.0], [21500.0, 1.0], [20900.0, 1.0], [21700.0, 3.0], [22300.0, 1.0], [22800.0, 1.0], [22700.0, 1.0], [22600.0, 1.0], [23400.0, 3.0], [23300.0, 1.0], [23500.0, 1.0], [23700.0, 2.0], [23800.0, 3.0], [23600.0, 2.0], [24500.0, 3.0], [23900.0, 3.0], [24100.0, 3.0], [24300.0, 1.0], [24200.0, 3.0], [24000.0, 2.0], [24400.0, 1.0], [25400.0, 10.0], [25500.0, 7.0], [24700.0, 6.0], [24800.0, 10.0], [25200.0, 10.0], [25000.0, 7.0], [24600.0, 2.0], [25300.0, 13.0], [24900.0, 11.0], [25100.0, 10.0], [25800.0, 3.0], [25900.0, 9.0], [26200.0, 4.0], [26100.0, 4.0], [26300.0, 5.0], [26500.0, 2.0], [26400.0, 1.0], [25700.0, 6.0], [25600.0, 7.0], [26000.0, 2.0], [26600.0, 3.0], [27000.0, 1.0], [27500.0, 3.0], [27400.0, 2.0], [27600.0, 5.0], [27300.0, 3.0], [27200.0, 1.0], [26700.0, 1.0], [26900.0, 1.0], [28100.0, 2.0], [28300.0, 1.0], [27700.0, 2.0], [28000.0, 1.0], [28800.0, 1.0], [29300.0, 1.0], [29500.0, 1.0], [29400.0, 1.0], [29000.0, 1.0], [29200.0, 2.0], [28700.0, 1.0], [28900.0, 1.0], [30500.0, 2.0], [30100.0, 6.0], [30600.0, 2.0], [30700.0, 1.0], [30200.0, 1.0], [29700.0, 2.0], [29900.0, 1.0], [30000.0, 2.0], [29800.0, 1.0], [31300.0, 2.0], [31700.0, 3.0], [31000.0, 2.0], [31100.0, 1.0], [30900.0, 2.0], [31200.0, 2.0], [31400.0, 1.0], [31500.0, 1.0], [32400.0, 4.0], [32700.0, 2.0], [32500.0, 2.0], [32100.0, 1.0], [32600.0, 1.0], [32200.0, 1.0], [31800.0, 1.0], [34600.0, 2.0], [33600.0, 1.0], [33400.0, 1.0], [33800.0, 1.0], [34200.0, 2.0], [34800.0, 2.0], [34400.0, 1.0], [33200.0, 1.0], [32800.0, 1.0], [33000.0, 1.0], [35000.0, 3.0], [35600.0, 3.0], [36400.0, 3.0], [36800.0, 3.0], [36200.0, 1.0], [35400.0, 1.0], [35800.0, 3.0], [35200.0, 2.0], [37400.0, 1.0], [37600.0, 2.0], [38200.0, 2.0], [37800.0, 1.0], [37200.0, 1.0], [39200.0, 1.0], [39800.0, 3.0], [40600.0, 1.0], [40800.0, 1.0], [39600.0, 2.0], [41000.0, 1.0], [41400.0, 2.0], [41800.0, 1.0], [41200.0, 1.0]], "isOverall": false, "label": "AI request completed", "isController": false}], "supportsControllersDiscrimination": true, "granularity": 100, "maxX": 41800.0, "title": "Response Time Distribution"}},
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
        data: {"result": {"minY": 185.0, "minX": 2.0, "ticks": [[0, "Requests having \nresponse time <= 500ms"], [1, "Requests having \nresponse time > 500ms and <= 1,500ms"], [2, "Requests having \nresponse time > 1,500ms"], [3, "Requests in error"]], "maxY": 188.0, "series": [{"data": [], "color": "#9ACD32", "isOverall": false, "label": "Requests having \nresponse time <= 500ms", "isController": false}, {"data": [], "color": "yellow", "isOverall": false, "label": "Requests having \nresponse time > 500ms and <= 1,500ms", "isController": false}, {"data": [[2.0, 185.0]], "color": "orange", "isOverall": false, "label": "Requests having \nresponse time > 1,500ms", "isController": false}, {"data": [[3.0, 188.0]], "color": "#FF6347", "isOverall": false, "label": "Requests in error", "isController": false}], "supportsControllersDiscrimination": false, "maxX": 3.0, "title": "Synthetic Response Times Distribution"}},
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
        data: {"result": {"minY": 93.4081632653061, "minX": 1.79666922E12, "maxY": 100.0, "series": [{"data": [[1.79666934E12, 97.90551181102362], [1.79666928E12, 100.0], [1.79666922E12, 93.4081632653061]], "isOverall": false, "label": "Guests", "isController": false}], "supportsControllersDiscrimination": false, "granularity": 60000, "maxX": 1.79666934E12, "title": "Active Threads Over Time"}},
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
        data: {"result": {"minY": 2955.0, "minX": 46.0, "maxY": 36837.0, "series": [{"data": [[46.0, 3023.0], [47.0, 2955.0], [55.0, 3930.0], [58.0, 24982.0], [61.0, 14726.5], [60.0, 25615.0], [63.0, 25536.0], [66.0, 23688.0], [64.0, 36837.0], [72.0, 5647.0], [77.0, 6124.0], [78.0, 15857.0], [84.0, 25338.0], [95.0, 7890.0], [100.0, 28211.64606741572]], "isOverall": false, "label": "AI request completed", "isController": false}, {"data": [[98.42091152815016, 27611.530831099197]], "isOverall": false, "label": "AI request completed-Aggregated", "isController": false}], "supportsControllersDiscrimination": true, "maxX": 100.0, "title": "Time VS Threads"}},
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
        data : {"result": {"minY": 0.0, "minX": 1.79666922E12, "maxY": 4.9E-324, "series": [{"data": [[1.79666934E12, 0.0], [1.79666928E12, 0.0], [1.79666922E12, 0.0]], "isOverall": false, "label": "Bytes received per second", "isController": false}, {"data": [[1.79666934E12, 0.0], [1.79666928E12, 0.0], [1.79666922E12, 0.0]], "isOverall": false, "label": "Bytes sent per second", "isController": false}], "supportsControllersDiscrimination": false, "granularity": 60000, "maxX": 1.79666934E12, "title": "Bytes Throughput Over Time"}},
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
        data: {"result": {"minY": 15568.204081632653, "minX": 1.79666922E12, "maxY": 32240.95431472079, "series": [{"data": [[1.79666934E12, 25077.094488188977], [1.79666928E12, 32240.95431472079], [1.79666922E12, 15568.204081632653]], "isOverall": false, "label": "AI request completed", "isController": false}], "supportsControllersDiscrimination": true, "granularity": 60000, "maxX": 1.79666934E12, "title": "Response Time Over Time"}},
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
        data: {"result": {"minY": 0.0, "minX": 1.79666922E12, "maxY": 4.9E-324, "series": [{"data": [[1.79666934E12, 0.0], [1.79666928E12, 0.0], [1.79666922E12, 0.0]], "isOverall": false, "label": "AI request completed", "isController": false}], "supportsControllersDiscrimination": true, "granularity": 60000, "maxX": 1.79666934E12, "title": "Latencies Over Time"}},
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
        data: {"result": {"minY": 0.0, "minX": 1.79666922E12, "maxY": 4.9E-324, "series": [{"data": [[1.79666934E12, 0.0], [1.79666928E12, 0.0], [1.79666922E12, 0.0]], "isOverall": false, "label": "AI request completed", "isController": false}], "supportsControllersDiscrimination": true, "granularity": 60000, "maxX": 1.79666934E12, "title": "Connect Time Over Time"}},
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
        data: {"result": {"minY": 2955.0, "minX": 1.79666922E12, "maxY": 41850.0, "series": [{"data": [[1.79666934E12, 36837.0], [1.79666928E12, 41850.0], [1.79666922E12, 23843.0]], "isOverall": false, "label": "Max", "isController": false}, {"data": [[1.79666934E12, 31269.0], [1.79666928E12, 24596.0], [1.79666922E12, 2955.0]], "isOverall": false, "label": "Min", "isController": false}, {"data": [[1.79666934E12, 36837.0], [1.79666928E12, 40490.6], [1.79666922E12, 23432.0]], "isOverall": false, "label": "90th percentile", "isController": false}, {"data": [[1.79666934E12, 36837.0], [1.79666928E12, 41808.08], [1.79666922E12, 23843.0]], "isOverall": false, "label": "99th percentile", "isController": false}, {"data": [[1.79666934E12, 33295.0], [1.79666928E12, 34838.0], [1.79666922E12, 16784.0]], "isOverall": false, "label": "Median", "isController": false}, {"data": [[1.79666934E12, 36837.0], [1.79666928E12, 41189.0], [1.79666922E12, 23680.0]], "isOverall": false, "label": "95th percentile", "isController": false}], "supportsControllersDiscrimination": false, "granularity": 60000, "maxX": 1.79666934E12, "title": "Response Time Percentiles Over Time (successful requests only)"}},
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
    data: {"result": {"minY": 19030.0, "minX": 1.0, "maxY": 37253.0, "series": [{"data": [[1.0, 19030.0], [2.0, 34311.0], [4.0, 31446.0], [8.0, 32781.5], [9.0, 36837.0], [5.0, 37253.0], [3.0, 31782.0], [6.0, 27547.5], [7.0, 32267.0]], "isOverall": false, "label": "Successes", "isController": false}, {"data": [[2.0, 28195.0], [4.0, 25185.0], [8.0, 25493.0], [1.0, 25162.0], [9.0, 25103.0], [5.0, 25371.5], [3.0, 25911.0], [6.0, 25590.5], [7.0, 26071.0]], "isOverall": false, "label": "Failures", "isController": false}], "supportsControllersDiscrimination": false, "granularity": 1000, "maxX": 9.0, "title": "Response Time Vs Request"}},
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
    data: {"result": {"minY": 0.0, "minX": 1.0, "maxY": 4.9E-324, "series": [{"data": [[1.0, 0.0], [2.0, 0.0], [4.0, 0.0], [8.0, 0.0], [9.0, 0.0], [5.0, 0.0], [3.0, 0.0], [6.0, 0.0], [7.0, 0.0]], "isOverall": false, "label": "Successes", "isController": false}, {"data": [[2.0, 0.0], [4.0, 0.0], [8.0, 0.0], [1.0, 0.0], [9.0, 0.0], [5.0, 0.0], [3.0, 0.0], [6.0, 0.0], [7.0, 0.0]], "isOverall": false, "label": "Failures", "isController": false}], "supportsControllersDiscrimination": false, "granularity": 1000, "maxX": 9.0, "title": "Latencies Vs Request"}},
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
        data: {"result": {"minY": 0.45, "minX": 1.79666922E12, "maxY": 3.283333333333333, "series": [{"data": [[1.79666934E12, 0.45], [1.79666928E12, 3.283333333333333], [1.79666922E12, 2.4833333333333334]], "isOverall": false, "label": "hitsPerSecond", "isController": false}], "supportsControllersDiscrimination": false, "granularity": 60000, "maxX": 1.79666934E12, "title": "Hits Per Second"}},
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
        data: {"result": {"minY": 0.08333333333333333, "minX": 1.79666922E12, "maxY": 2.183333333333333, "series": [{"data": [[1.79666934E12, 0.08333333333333333], [1.79666928E12, 2.183333333333333], [1.79666922E12, 0.8166666666666667]], "isOverall": false, "label": "200", "isController": false}, {"data": [[1.79666934E12, 2.033333333333333], [1.79666928E12, 1.1]], "isOverall": false, "label": "500", "isController": false}], "supportsControllersDiscrimination": false, "granularity": 60000, "maxX": 1.79666934E12, "title": "Codes Per Second"}},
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
        data: {"result": {"minY": 0.08333333333333333, "minX": 1.79666922E12, "maxY": 2.183333333333333, "series": [{"data": [[1.79666934E12, 0.08333333333333333], [1.79666928E12, 2.183333333333333], [1.79666922E12, 0.8166666666666667]], "isOverall": false, "label": "AI request completed-success", "isController": false}, {"data": [[1.79666934E12, 2.033333333333333], [1.79666928E12, 1.1]], "isOverall": false, "label": "AI request completed-failure", "isController": false}], "supportsControllersDiscrimination": true, "granularity": 60000, "maxX": 1.79666934E12, "title": "Transactions Per Second"}},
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
        data: {"result": {"minY": 0.08333333333333333, "minX": 1.79666922E12, "maxY": 2.183333333333333, "series": [{"data": [[1.79666934E12, 0.08333333333333333], [1.79666928E12, 2.183333333333333], [1.79666922E12, 0.8166666666666667]], "isOverall": false, "label": "Transaction-success", "isController": false}, {"data": [[1.79666934E12, 2.033333333333333], [1.79666928E12, 1.1]], "isOverall": false, "label": "Transaction-failure", "isController": false}], "supportsControllersDiscrimination": true, "granularity": 60000, "maxX": 1.79666934E12, "title": "Total Transactions Per Second"}},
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

