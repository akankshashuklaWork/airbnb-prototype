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
        data: {"result": {"minY": 2.0, "minX": 0.0, "maxY": 28125.0, "series": [{"data": [[0.0, 2.0], [0.1, 2.0], [0.2, 4.0], [0.3, 2653.0], [0.4, 2851.0], [0.5, 2957.0], [0.6, 2958.0], [0.7, 2960.0], [0.8, 2974.0], [0.9, 3143.0], [1.0, 3200.0], [1.1, 3249.0], [1.2, 3263.0], [1.3, 3321.0], [1.4, 3325.0], [1.5, 3361.0], [1.6, 3376.0], [1.7, 3406.0], [1.8, 3415.0], [1.9, 3420.0], [2.0, 3435.0], [2.1, 3445.0], [2.2, 3453.0], [2.3, 3534.0], [2.4, 3542.0], [2.5, 3555.0], [2.6, 3563.0], [2.7, 3573.0], [2.8, 3579.0], [2.9, 3633.0], [3.0, 3647.0], [3.1, 3714.0], [3.2, 3731.0], [3.3, 3754.0], [3.4, 3798.0], [3.5, 3802.0], [3.6, 3815.0], [3.7, 3849.0], [3.8, 3852.0], [3.9, 3858.0], [4.0, 3901.0], [4.1, 3947.0], [4.2, 3949.0], [4.3, 3994.0], [4.4, 4041.0], [4.5, 4048.0], [4.6, 4055.0], [4.7, 4062.0], [4.8, 4114.0], [4.9, 4136.0], [5.0, 4149.0], [5.1, 4183.0], [5.2, 4188.0], [5.3, 4196.0], [5.4, 4210.0], [5.5, 4234.0], [5.6, 4240.0], [5.7, 4260.0], [5.8, 4261.0], [5.9, 4286.0], [6.0, 4302.0], [6.1, 4348.0], [6.2, 4383.0], [6.3, 4443.0], [6.4, 4463.0], [6.5, 4484.0], [6.6, 4513.0], [6.7, 4528.0], [6.8, 4556.0], [6.9, 4559.0], [7.0, 4562.0], [7.1, 4576.0], [7.2, 4587.0], [7.3, 4602.0], [7.4, 4606.0], [7.5, 4615.0], [7.6, 4648.0], [7.7, 4670.0], [7.8, 4686.0], [7.9, 4734.0], [8.0, 4736.0], [8.1, 4741.0], [8.2, 4755.0], [8.3, 4761.0], [8.4, 4783.0], [8.5, 4802.0], [8.6, 4814.0], [8.7, 4855.0], [8.8, 4867.0], [8.9, 4873.0], [9.0, 4907.0], [9.1, 4915.0], [9.2, 4933.0], [9.3, 4953.0], [9.4, 4972.0], [9.5, 4974.0], [9.6, 4984.0], [9.7, 4989.0], [9.8, 5007.0], [9.9, 5013.0], [10.0, 5038.0], [10.1, 5072.0], [10.2, 5092.0], [10.3, 5099.0], [10.4, 5169.0], [10.5, 5175.0], [10.6, 5179.0], [10.7, 5193.0], [10.8, 5204.0], [10.9, 5239.0], [11.0, 5255.0], [11.1, 5271.0], [11.2, 5296.0], [11.3, 5308.0], [11.4, 5333.0], [11.5, 5362.0], [11.6, 5372.0], [11.7, 5409.0], [11.8, 5461.0], [11.9, 5502.0], [12.0, 5517.0], [12.1, 5529.0], [12.2, 5541.0], [12.3, 5604.0], [12.4, 5623.0], [12.5, 5650.0], [12.6, 5717.0], [12.7, 5760.0], [12.8, 5837.0], [12.9, 5890.0], [13.0, 5935.0], [13.1, 5956.0], [13.2, 5970.0], [13.3, 5993.0], [13.4, 6017.0], [13.5, 6055.0], [13.6, 6059.0], [13.7, 6083.0], [13.8, 6111.0], [13.9, 6129.0], [14.0, 6133.0], [14.1, 6159.0], [14.2, 6165.0], [14.3, 6181.0], [14.4, 6193.0], [14.5, 6200.0], [14.6, 6219.0], [14.7, 6223.0], [14.8, 6230.0], [14.9, 6241.0], [15.0, 6249.0], [15.1, 6250.0], [15.2, 6266.0], [15.3, 6280.0], [15.4, 6282.0], [15.5, 6304.0], [15.6, 6310.0], [15.7, 6319.0], [15.8, 6336.0], [15.9, 6342.0], [16.0, 6364.0], [16.1, 6366.0], [16.2, 6379.0], [16.3, 6397.0], [16.4, 6418.0], [16.5, 6433.0], [16.6, 6446.0], [16.7, 6452.0], [16.8, 6457.0], [16.9, 6477.0], [17.0, 6494.0], [17.1, 6512.0], [17.2, 6528.0], [17.3, 6543.0], [17.4, 6563.0], [17.5, 6582.0], [17.6, 6586.0], [17.7, 6600.0], [17.8, 6611.0], [17.9, 6632.0], [18.0, 6639.0], [18.1, 6641.0], [18.2, 6648.0], [18.3, 6661.0], [18.4, 6672.0], [18.5, 6679.0], [18.6, 6687.0], [18.7, 6694.0], [18.8, 6700.0], [18.9, 6703.0], [19.0, 6713.0], [19.1, 6733.0], [19.2, 6736.0], [19.3, 6753.0], [19.4, 6766.0], [19.5, 6786.0], [19.6, 6797.0], [19.7, 6810.0], [19.8, 6812.0], [19.9, 6839.0], [20.0, 6846.0], [20.1, 6848.0], [20.2, 6864.0], [20.3, 6864.0], [20.4, 6889.0], [20.5, 6927.0], [20.6, 6933.0], [20.7, 6966.0], [20.8, 6999.0], [20.9, 7011.0], [21.0, 7034.0], [21.1, 7051.0], [21.2, 7052.0], [21.3, 7067.0], [21.4, 7080.0], [21.5, 7115.0], [21.6, 7129.0], [21.7, 7144.0], [21.8, 7157.0], [21.9, 7180.0], [22.0, 7186.0], [22.1, 7218.0], [22.2, 7238.0], [22.3, 7260.0], [22.4, 7270.0], [22.5, 7281.0], [22.6, 7290.0], [22.7, 7305.0], [22.8, 7312.0], [22.9, 7323.0], [23.0, 7329.0], [23.1, 7331.0], [23.2, 7342.0], [23.3, 7353.0], [23.4, 7367.0], [23.5, 7382.0], [23.6, 7403.0], [23.7, 7411.0], [23.8, 7420.0], [23.9, 7428.0], [24.0, 7431.0], [24.1, 7440.0], [24.2, 7452.0], [24.3, 7458.0], [24.4, 7461.0], [24.5, 7473.0], [24.6, 7487.0], [24.7, 7500.0], [24.8, 7506.0], [24.9, 7509.0], [25.0, 7517.0], [25.1, 7517.0], [25.2, 7531.0], [25.3, 7539.0], [25.4, 7546.0], [25.5, 7563.0], [25.6, 7564.0], [25.7, 7569.0], [25.8, 7585.0], [25.9, 7590.0], [26.0, 7593.0], [26.1, 7626.0], [26.2, 7634.0], [26.3, 7640.0], [26.4, 7668.0], [26.5, 7676.0], [26.6, 7694.0], [26.7, 7700.0], [26.8, 7719.0], [26.9, 7736.0], [27.0, 7748.0], [27.1, 7775.0], [27.2, 7801.0], [27.3, 7805.0], [27.4, 7812.0], [27.5, 7829.0], [27.6, 7845.0], [27.7, 7854.0], [27.8, 7877.0], [27.9, 7894.0], [28.0, 7926.0], [28.1, 7932.0], [28.2, 7937.0], [28.3, 7944.0], [28.4, 7952.0], [28.5, 7979.0], [28.6, 7995.0], [28.7, 8020.0], [28.8, 8029.0], [28.9, 8053.0], [29.0, 8086.0], [29.1, 8106.0], [29.2, 8128.0], [29.3, 8153.0], [29.4, 8153.0], [29.5, 8178.0], [29.6, 8186.0], [29.7, 8204.0], [29.8, 8208.0], [29.9, 8235.0], [30.0, 8247.0], [30.1, 8262.0], [30.2, 8280.0], [30.3, 8317.0], [30.4, 8334.0], [30.5, 8358.0], [30.6, 8379.0], [30.7, 8385.0], [30.8, 8399.0], [30.9, 8402.0], [31.0, 8403.0], [31.1, 8411.0], [31.2, 8417.0], [31.3, 8421.0], [31.4, 8424.0], [31.5, 8428.0], [31.6, 8430.0], [31.7, 8437.0], [31.8, 8438.0], [31.9, 8450.0], [32.0, 8466.0], [32.1, 8474.0], [32.2, 8505.0], [32.3, 8515.0], [32.4, 8519.0], [32.5, 8539.0], [32.6, 8541.0], [32.7, 8544.0], [32.8, 8578.0], [32.9, 8591.0], [33.0, 8595.0], [33.1, 8617.0], [33.2, 8632.0], [33.3, 8634.0], [33.4, 8638.0], [33.5, 8646.0], [33.6, 8662.0], [33.7, 8674.0], [33.8, 8683.0], [33.9, 8691.0], [34.0, 8702.0], [34.1, 8707.0], [34.2, 8724.0], [34.3, 8730.0], [34.4, 8734.0], [34.5, 8742.0], [34.6, 8753.0], [34.7, 8763.0], [34.8, 8776.0], [34.9, 8781.0], [35.0, 8796.0], [35.1, 8823.0], [35.2, 8828.0], [35.3, 8846.0], [35.4, 8850.0], [35.5, 8854.0], [35.6, 8872.0], [35.7, 8892.0], [35.8, 8908.0], [35.9, 8938.0], [36.0, 8954.0], [36.1, 8973.0], [36.2, 8982.0], [36.3, 8993.0], [36.4, 8995.0], [36.5, 9010.0], [36.6, 9017.0], [36.7, 9021.0], [36.8, 9035.0], [36.9, 9046.0], [37.0, 9076.0], [37.1, 9084.0], [37.2, 9088.0], [37.3, 9110.0], [37.4, 9119.0], [37.5, 9125.0], [37.6, 9148.0], [37.7, 9158.0], [37.8, 9161.0], [37.9, 9166.0], [38.0, 9166.0], [38.1, 9186.0], [38.2, 9206.0], [38.3, 9212.0], [38.4, 9215.0], [38.5, 9223.0], [38.6, 9230.0], [38.7, 9236.0], [38.8, 9238.0], [38.9, 9254.0], [39.0, 9259.0], [39.1, 9266.0], [39.2, 9270.0], [39.3, 9279.0], [39.4, 9286.0], [39.5, 9309.0], [39.6, 9314.0], [39.7, 9326.0], [39.8, 9337.0], [39.9, 9349.0], [40.0, 9355.0], [40.1, 9373.0], [40.2, 9384.0], [40.3, 9395.0], [40.4, 9424.0], [40.5, 9435.0], [40.6, 9439.0], [40.7, 9440.0], [40.8, 9453.0], [40.9, 9494.0], [41.0, 9501.0], [41.1, 9508.0], [41.2, 9527.0], [41.3, 9538.0], [41.4, 9570.0], [41.5, 9579.0], [41.6, 9584.0], [41.7, 9587.0], [41.8, 9595.0], [41.9, 9616.0], [42.0, 9648.0], [42.1, 9653.0], [42.2, 9673.0], [42.3, 9685.0], [42.4, 9714.0], [42.5, 9719.0], [42.6, 9758.0], [42.7, 9771.0], [42.8, 9773.0], [42.9, 9798.0], [43.0, 9837.0], [43.1, 9844.0], [43.2, 9854.0], [43.3, 9867.0], [43.4, 9872.0], [43.5, 9888.0], [43.6, 9895.0], [43.7, 9908.0], [43.8, 9916.0], [43.9, 9945.0], [44.0, 9964.0], [44.1, 10000.0], [44.2, 10019.0], [44.3, 10028.0], [44.4, 10033.0], [44.5, 10044.0], [44.6, 10059.0], [44.7, 10066.0], [44.8, 10072.0], [44.9, 10112.0], [45.0, 10129.0], [45.1, 10137.0], [45.2, 10146.0], [45.3, 10155.0], [45.4, 10166.0], [45.5, 10180.0], [45.6, 10202.0], [45.7, 10219.0], [45.8, 10226.0], [45.9, 10244.0], [46.0, 10260.0], [46.1, 10269.0], [46.2, 10288.0], [46.3, 10327.0], [46.4, 10337.0], [46.5, 10349.0], [46.6, 10356.0], [46.7, 10367.0], [46.8, 10375.0], [46.9, 10378.0], [47.0, 10381.0], [47.1, 10390.0], [47.2, 10405.0], [47.3, 10407.0], [47.4, 10422.0], [47.5, 10426.0], [47.6, 10435.0], [47.7, 10443.0], [47.8, 10463.0], [47.9, 10471.0], [48.0, 10480.0], [48.1, 10484.0], [48.2, 10495.0], [48.3, 10500.0], [48.4, 10503.0], [48.5, 10523.0], [48.6, 10533.0], [48.7, 10551.0], [48.8, 10578.0], [48.9, 10578.0], [49.0, 10581.0], [49.1, 10595.0], [49.2, 10597.0], [49.3, 10603.0], [49.4, 10608.0], [49.5, 10627.0], [49.6, 10644.0], [49.7, 10657.0], [49.8, 10709.0], [49.9, 10743.0], [50.0, 10754.0], [50.1, 10775.0], [50.2, 10783.0], [50.3, 10787.0], [50.4, 10789.0], [50.5, 10796.0], [50.6, 10806.0], [50.7, 10833.0], [50.8, 10841.0], [50.9, 10890.0], [51.0, 10921.0], [51.1, 10936.0], [51.2, 10936.0], [51.3, 10958.0], [51.4, 10964.0], [51.5, 10974.0], [51.6, 10983.0], [51.7, 11000.0], [51.8, 11007.0], [51.9, 11023.0], [52.0, 11031.0], [52.1, 11031.0], [52.2, 11047.0], [52.3, 11049.0], [52.4, 11057.0], [52.5, 11067.0], [52.6, 11094.0], [52.7, 11096.0], [52.8, 11098.0], [52.9, 11104.0], [53.0, 11110.0], [53.1, 11118.0], [53.2, 11121.0], [53.3, 11131.0], [53.4, 11144.0], [53.5, 11154.0], [53.6, 11159.0], [53.7, 11160.0], [53.8, 11174.0], [53.9, 11193.0], [54.0, 11204.0], [54.1, 11219.0], [54.2, 11241.0], [54.3, 11247.0], [54.4, 11283.0], [54.5, 11285.0], [54.6, 11291.0], [54.7, 11302.0], [54.8, 11311.0], [54.9, 11315.0], [55.0, 11335.0], [55.1, 11340.0], [55.2, 11387.0], [55.3, 11391.0], [55.4, 11433.0], [55.5, 11497.0], [55.6, 11513.0], [55.7, 11530.0], [55.8, 11559.0], [55.9, 11599.0], [56.0, 11604.0], [56.1, 11643.0], [56.2, 11645.0], [56.3, 11645.0], [56.4, 11682.0], [56.5, 11688.0], [56.6, 11712.0], [56.7, 11728.0], [56.8, 11757.0], [56.9, 11767.0], [57.0, 11784.0], [57.1, 11807.0], [57.2, 11843.0], [57.3, 11874.0], [57.4, 11894.0], [57.5, 11920.0], [57.6, 11947.0], [57.7, 11973.0], [57.8, 11985.0], [57.9, 12004.0], [58.0, 12044.0], [58.1, 12084.0], [58.2, 12119.0], [58.3, 12129.0], [58.4, 12142.0], [58.5, 12148.0], [58.6, 12170.0], [58.7, 12187.0], [58.8, 12211.0], [58.9, 12253.0], [59.0, 12291.0], [59.1, 12317.0], [59.2, 12347.0], [59.3, 12361.0], [59.4, 12378.0], [59.5, 12413.0], [59.6, 12419.0], [59.7, 12448.0], [59.8, 12470.0], [59.9, 12472.0], [60.0, 12487.0], [60.1, 12507.0], [60.2, 12520.0], [60.3, 12544.0], [60.4, 12548.0], [60.5, 12553.0], [60.6, 12574.0], [60.7, 12579.0], [60.8, 12592.0], [60.9, 12601.0], [61.0, 12607.0], [61.1, 12625.0], [61.2, 12626.0], [61.3, 12646.0], [61.4, 12654.0], [61.5, 12657.0], [61.6, 12675.0], [61.7, 12704.0], [61.8, 12733.0], [61.9, 12754.0], [62.0, 12769.0], [62.1, 12784.0], [62.2, 12788.0], [62.3, 12826.0], [62.4, 12849.0], [62.5, 12862.0], [62.6, 12869.0], [62.7, 12874.0], [62.8, 12896.0], [62.9, 12897.0], [63.0, 12898.0], [63.1, 12929.0], [63.2, 12952.0], [63.3, 12964.0], [63.4, 13017.0], [63.5, 13029.0], [63.6, 13075.0], [63.7, 13084.0], [63.8, 13102.0], [63.9, 13122.0], [64.0, 13136.0], [64.1, 13139.0], [64.2, 13152.0], [64.3, 13174.0], [64.4, 13180.0], [64.5, 13195.0], [64.6, 13214.0], [64.7, 13237.0], [64.8, 13246.0], [64.9, 13266.0], [65.0, 13279.0], [65.1, 13289.0], [65.2, 13296.0], [65.3, 13339.0], [65.4, 13347.0], [65.5, 13361.0], [65.6, 13380.0], [65.7, 13387.0], [65.8, 13388.0], [65.9, 13400.0], [66.0, 13407.0], [66.1, 13411.0], [66.2, 13412.0], [66.3, 13426.0], [66.4, 13453.0], [66.5, 13466.0], [66.6, 13474.0], [66.7, 13493.0], [66.8, 13500.0], [66.9, 13518.0], [67.0, 13534.0], [67.1, 13548.0], [67.2, 13561.0], [67.3, 13582.0], [67.4, 13584.0], [67.5, 13595.0], [67.6, 13607.0], [67.7, 13616.0], [67.8, 13643.0], [67.9, 13666.0], [68.0, 13684.0], [68.1, 13701.0], [68.2, 13706.0], [68.3, 13715.0], [68.4, 13740.0], [68.5, 13759.0], [68.6, 13772.0], [68.7, 13785.0], [68.8, 13790.0], [68.9, 13797.0], [69.0, 13815.0], [69.1, 13843.0], [69.2, 13889.0], [69.3, 13902.0], [69.4, 13927.0], [69.5, 13936.0], [69.6, 13952.0], [69.7, 13969.0], [69.8, 13997.0], [69.9, 14021.0], [70.0, 14031.0], [70.1, 14051.0], [70.2, 14060.0], [70.3, 14063.0], [70.4, 14086.0], [70.5, 14095.0], [70.6, 14098.0], [70.7, 14114.0], [70.8, 14116.0], [70.9, 14127.0], [71.0, 14129.0], [71.1, 14142.0], [71.2, 14167.0], [71.3, 14173.0], [71.4, 14190.0], [71.5, 14211.0], [71.6, 14239.0], [71.7, 14248.0], [71.8, 14289.0], [71.9, 14294.0], [72.0, 14328.0], [72.1, 14365.0], [72.2, 14375.0], [72.3, 14387.0], [72.4, 14392.0], [72.5, 14458.0], [72.6, 14477.0], [72.7, 14486.0], [72.8, 14516.0], [72.9, 14528.0], [73.0, 14543.0], [73.1, 14558.0], [73.2, 14570.0], [73.3, 14583.0], [73.4, 14596.0], [73.5, 14632.0], [73.6, 14680.0], [73.7, 14690.0], [73.8, 14740.0], [73.9, 14767.0], [74.0, 14851.0], [74.1, 14880.0], [74.2, 14922.0], [74.3, 14931.0], [74.4, 14956.0], [74.5, 14967.0], [74.6, 15003.0], [74.7, 15022.0], [74.8, 15057.0], [74.9, 15077.0], [75.0, 15084.0], [75.1, 15109.0], [75.2, 15134.0], [75.3, 15141.0], [75.4, 15163.0], [75.5, 15194.0], [75.6, 15243.0], [75.7, 15256.0], [75.8, 15270.0], [75.9, 15300.0], [76.0, 15367.0], [76.1, 15406.0], [76.2, 15434.0], [76.3, 15444.0], [76.4, 15456.0], [76.5, 15483.0], [76.6, 15522.0], [76.7, 15529.0], [76.8, 15615.0], [76.9, 15666.0], [77.0, 15683.0], [77.1, 15709.0], [77.2, 15733.0], [77.3, 15768.0], [77.4, 15779.0], [77.5, 15796.0], [77.6, 15819.0], [77.7, 15842.0], [77.8, 15852.0], [77.9, 15923.0], [78.0, 15955.0], [78.1, 15974.0], [78.2, 15983.0], [78.3, 15999.0], [78.4, 16014.0], [78.5, 16020.0], [78.6, 16021.0], [78.7, 16026.0], [78.8, 16045.0], [78.9, 16090.0], [79.0, 16139.0], [79.1, 16144.0], [79.2, 16160.0], [79.3, 16188.0], [79.4, 16232.0], [79.5, 16291.0], [79.6, 16322.0], [79.7, 16361.0], [79.8, 16476.0], [79.9, 16567.0], [80.0, 16615.0], [80.1, 16711.0], [80.2, 16791.0], [80.3, 16892.0], [80.4, 16920.0], [80.5, 17009.0], [80.6, 17051.0], [80.7, 17195.0], [80.8, 17263.0], [80.9, 17378.0], [81.0, 17458.0], [81.1, 17483.0], [81.2, 17508.0], [81.3, 17583.0], [81.4, 17626.0], [81.5, 17651.0], [81.6, 17740.0], [81.7, 17839.0], [81.8, 17918.0], [81.9, 18195.0], [82.0, 18305.0], [82.1, 18536.0], [82.2, 18614.0], [82.3, 18733.0], [82.4, 18874.0], [82.5, 19035.0], [82.6, 19125.0], [82.7, 19255.0], [82.8, 19360.0], [82.9, 19378.0], [83.0, 19491.0], [83.1, 19599.0], [83.2, 19677.0], [83.3, 19701.0], [83.4, 19750.0], [83.5, 19875.0], [83.6, 19949.0], [83.7, 20004.0], [83.8, 20079.0], [83.9, 20213.0], [84.0, 20367.0], [84.1, 20395.0], [84.2, 20414.0], [84.3, 20468.0], [84.4, 20498.0], [84.5, 20531.0], [84.6, 20679.0], [84.7, 20751.0], [84.8, 20856.0], [84.9, 21066.0], [85.0, 21120.0], [85.1, 21194.0], [85.2, 21247.0], [85.3, 21300.0], [85.4, 21347.0], [85.5, 21392.0], [85.6, 21444.0], [85.7, 21498.0], [85.8, 21663.0], [85.9, 21715.0], [86.0, 21759.0], [86.1, 21796.0], [86.2, 21860.0], [86.3, 21895.0], [86.4, 21950.0], [86.5, 21956.0], [86.6, 21994.0], [86.7, 22045.0], [86.8, 22070.0], [86.9, 22175.0], [87.0, 22221.0], [87.1, 22299.0], [87.2, 22380.0], [87.3, 22396.0], [87.4, 22485.0], [87.5, 22513.0], [87.6, 22544.0], [87.7, 22591.0], [87.8, 22675.0], [87.9, 22715.0], [88.0, 22805.0], [88.1, 22814.0], [88.2, 22893.0], [88.3, 22915.0], [88.4, 22925.0], [88.5, 22938.0], [88.6, 22963.0], [88.7, 23014.0], [88.8, 23058.0], [88.9, 23074.0], [89.0, 23097.0], [89.1, 23108.0], [89.2, 23146.0], [89.3, 23148.0], [89.4, 23196.0], [89.5, 23260.0], [89.6, 23268.0], [89.7, 23358.0], [89.8, 23391.0], [89.9, 23410.0], [90.0, 23463.0], [90.1, 23543.0], [90.2, 23565.0], [90.3, 23574.0], [90.4, 23635.0], [90.5, 23666.0], [90.6, 23677.0], [90.7, 23699.0], [90.8, 23729.0], [90.9, 23759.0], [91.0, 23773.0], [91.1, 23818.0], [91.2, 23821.0], [91.3, 23840.0], [91.4, 23875.0], [91.5, 23938.0], [91.6, 23958.0], [91.7, 23968.0], [91.8, 23974.0], [91.9, 23984.0], [92.0, 24011.0], [92.1, 24045.0], [92.2, 24066.0], [92.3, 24110.0], [92.4, 24127.0], [92.5, 24199.0], [92.6, 24206.0], [92.7, 24218.0], [92.8, 24257.0], [92.9, 24270.0], [93.0, 24308.0], [93.1, 24325.0], [93.2, 24335.0], [93.3, 24391.0], [93.4, 24415.0], [93.5, 24439.0], [93.6, 24454.0], [93.7, 24466.0], [93.8, 24476.0], [93.9, 24500.0], [94.0, 24516.0], [94.1, 24560.0], [94.2, 24579.0], [94.3, 24594.0], [94.4, 24621.0], [94.5, 24639.0], [94.6, 24659.0], [94.7, 24714.0], [94.8, 24750.0], [94.9, 24789.0], [95.0, 24799.0], [95.1, 24809.0], [95.2, 24815.0], [95.3, 24831.0], [95.4, 24847.0], [95.5, 24882.0], [95.6, 24902.0], [95.7, 24924.0], [95.8, 24958.0], [95.9, 24960.0], [96.0, 24961.0], [96.1, 24972.0], [96.2, 25031.0], [96.3, 25048.0], [96.4, 25069.0], [96.5, 25072.0], [96.6, 25119.0], [96.7, 25137.0], [96.8, 25165.0], [96.9, 25189.0], [97.0, 25223.0], [97.1, 25251.0], [97.2, 25316.0], [97.3, 25351.0], [97.4, 25397.0], [97.5, 25464.0], [97.6, 25496.0], [97.7, 25549.0], [97.8, 25594.0], [97.9, 25632.0], [98.0, 25664.0], [98.1, 25691.0], [98.2, 25725.0], [98.3, 25741.0], [98.4, 25859.0], [98.5, 25875.0], [98.6, 25979.0], [98.7, 26045.0], [98.8, 26175.0], [98.9, 26302.0], [99.0, 26375.0], [99.1, 26379.0], [99.2, 26500.0], [99.3, 26779.0], [99.4, 26923.0], [99.5, 27135.0], [99.6, 27309.0], [99.7, 27561.0], [99.8, 27927.0], [99.9, 28049.0], [100.0, 28125.0]], "isOverall": false, "label": "AI request completed", "isController": false}], "supportsControllersDiscrimination": true, "maxX": 100.0, "title": "Response Time Percentiles"}},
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
        data: {"result": {"minY": 1.0, "minX": 0.0, "maxY": 32.0, "series": [{"data": [[0.0, 6.0], [2500.0, 1.0], [2600.0, 1.0], [2700.0, 1.0], [2800.0, 2.0], [2900.0, 8.0], [3000.0, 2.0], [3100.0, 2.0], [3200.0, 7.0], [3300.0, 9.0], [3400.0, 15.0], [3500.0, 12.0], [3700.0, 9.0], [3600.0, 6.0], [3800.0, 12.0], [3900.0, 9.0], [4000.0, 10.0], [4100.0, 14.0], [4200.0, 15.0], [4300.0, 6.0], [4500.0, 17.0], [4400.0, 8.0], [4600.0, 12.0], [4700.0, 16.0], [4800.0, 12.0], [5000.0, 13.0], [5100.0, 10.0], [4900.0, 18.0], [5200.0, 12.0], [5300.0, 10.0], [5500.0, 9.0], [5400.0, 5.0], [5600.0, 7.0], [5700.0, 4.0], [5800.0, 5.0], [5900.0, 10.0], [6000.0, 9.0], [6100.0, 17.0], [6300.0, 22.0], [6200.0, 22.0], [6400.0, 17.0], [6600.0, 26.0], [6500.0, 15.0], [6700.0, 19.0], [6800.0, 20.0], [6900.0, 9.0], [7100.0, 14.0], [7000.0, 15.0], [7200.0, 15.0], [7300.0, 20.0], [7400.0, 27.0], [7500.0, 32.0], [7600.0, 14.0], [7800.0, 17.0], [7900.0, 17.0], [7700.0, 13.0], [8100.0, 14.0], [8000.0, 10.0], [8200.0, 14.0], [8700.0, 24.0], [8600.0, 23.0], [8400.0, 31.0], [8300.0, 14.0], [8500.0, 20.0], [9100.0, 22.0], [9200.0, 30.0], [8800.0, 17.0], [8900.0, 17.0], [9000.0, 19.0], [9500.0, 20.0], [9400.0, 16.0], [9700.0, 13.0], [9300.0, 20.0], [9600.0, 13.0], [9800.0, 17.0], [10000.0, 18.0], [10100.0, 17.0], [9900.0, 10.0], [10200.0, 15.0], [10500.0, 22.0], [10300.0, 22.0], [10400.0, 27.0], [10700.0, 18.0], [10600.0, 13.0], [11200.0, 17.0], [11000.0, 27.0], [10900.0, 18.0], [11100.0, 27.0], [10800.0, 9.0], [11600.0, 16.0], [11500.0, 9.0], [11700.0, 11.0], [11400.0, 5.0], [11300.0, 15.0], [12200.0, 6.0], [12100.0, 14.0], [11900.0, 11.0], [12000.0, 7.0], [11800.0, 8.0], [12500.0, 19.0], [12700.0, 14.0], [12400.0, 14.0], [12600.0, 18.0], [12300.0, 11.0], [12800.0, 20.0], [13100.0, 18.0], [13000.0, 10.0], [13300.0, 16.0], [13200.0, 16.0], [12900.0, 6.0], [13700.0, 19.0], [13500.0, 19.0], [13600.0, 12.0], [13400.0, 21.0], [13800.0, 9.0], [14100.0, 19.0], [14200.0, 11.0], [14000.0, 19.0], [14300.0, 12.0], [13900.0, 13.0], [14600.0, 7.0], [14400.0, 8.0], [14500.0, 16.0], [14700.0, 6.0], [14800.0, 4.0], [15000.0, 11.0], [15100.0, 11.0], [14900.0, 10.0], [15200.0, 8.0], [15300.0, 5.0], [15700.0, 10.0], [15500.0, 6.0], [15800.0, 9.0], [15400.0, 11.0], [15600.0, 7.0], [16100.0, 10.0], [16200.0, 4.0], [15900.0, 10.0], [16000.0, 14.0], [16300.0, 5.0], [17200.0, 2.0], [16800.0, 2.0], [16400.0, 2.0], [17400.0, 5.0], [17000.0, 4.0], [16600.0, 2.0], [17800.0, 4.0], [18000.0, 1.0], [17600.0, 5.0], [18200.0, 1.0], [18600.0, 2.0], [19000.0, 2.0], [19200.0, 2.0], [19400.0, 3.0], [18800.0, 1.0], [19600.0, 4.0], [19800.0, 3.0], [20000.0, 4.0], [20400.0, 7.0], [20200.0, 1.0], [20600.0, 3.0], [21400.0, 4.0], [21000.0, 3.0], [21200.0, 4.0], [20800.0, 1.0], [21600.0, 2.0], [22400.0, 4.0], [22000.0, 4.0], [22200.0, 4.0], [21800.0, 5.0], [23000.0, 9.0], [22800.0, 5.0], [23200.0, 5.0], [23400.0, 6.0], [22600.0, 1.0], [24200.0, 9.0], [24400.0, 12.0], [23600.0, 9.0], [24000.0, 7.0], [23800.0, 10.0], [25000.0, 10.0], [24600.0, 7.0], [25400.0, 5.0], [24800.0, 13.0], [25200.0, 7.0], [25800.0, 5.0], [25600.0, 7.0], [26400.0, 2.0], [26000.0, 2.0], [26200.0, 1.0], [27200.0, 1.0], [28000.0, 2.0], [27800.0, 1.0], [16900.0, 4.0], [16700.0, 4.0], [16500.0, 4.0], [17100.0, 2.0], [17300.0, 3.0], [17500.0, 5.0], [18100.0, 1.0], [17700.0, 1.0], [17900.0, 1.0], [18300.0, 3.0], [18700.0, 4.0], [19300.0, 4.0], [19100.0, 2.0], [18900.0, 1.0], [18500.0, 1.0], [19500.0, 2.0], [19700.0, 3.0], [20100.0, 1.0], [20300.0, 5.0], [19900.0, 3.0], [20700.0, 3.0], [20500.0, 2.0], [21100.0, 3.0], [21300.0, 6.0], [21500.0, 1.0], [20900.0, 1.0], [22300.0, 5.0], [22500.0, 7.0], [21700.0, 7.0], [22100.0, 3.0], [21900.0, 7.0], [22900.0, 10.0], [23100.0, 10.0], [23500.0, 6.0], [22700.0, 4.0], [23300.0, 4.0], [23900.0, 13.0], [23700.0, 7.0], [24300.0, 10.0], [24500.0, 12.0], [24100.0, 6.0], [25500.0, 5.0], [25100.0, 8.0], [24900.0, 13.0], [24700.0, 9.0], [25300.0, 5.0], [25900.0, 4.0], [25700.0, 4.0], [26500.0, 2.0], [26300.0, 6.0], [26100.0, 1.0], [26700.0, 1.0], [26900.0, 4.0], [27300.0, 2.0], [27500.0, 1.0], [27100.0, 1.0], [27700.0, 1.0], [27900.0, 2.0], [28100.0, 1.0]], "isOverall": false, "label": "AI request completed", "isController": false}], "supportsControllersDiscrimination": true, "granularity": 100, "maxX": 28100.0, "title": "Response Time Distribution"}},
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
        data: {"result": {"minY": 6.0, "minX": 2.0, "ticks": [[0, "Requests having \nresponse time <= 500ms"], [1, "Requests having \nresponse time > 500ms and <= 1,500ms"], [2, "Requests having \nresponse time > 1,500ms"], [3, "Requests in error"]], "maxY": 2351.0, "series": [{"data": [], "color": "#9ACD32", "isOverall": false, "label": "Requests having \nresponse time <= 500ms", "isController": false}, {"data": [], "color": "yellow", "isOverall": false, "label": "Requests having \nresponse time > 500ms and <= 1,500ms", "isController": false}, {"data": [[2.0, 2351.0]], "color": "orange", "isOverall": false, "label": "Requests having \nresponse time > 1,500ms", "isController": false}, {"data": [[3.0, 6.0]], "color": "#FF6347", "isOverall": false, "label": "Requests in error", "isController": false}], "supportsControllersDiscrimination": false, "maxX": 3.0, "title": "Synthetic Response Times Distribution"}},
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
        data: {"result": {"minY": 56.0, "minX": 1.79666766E12, "maxY": 100.0, "series": [{"data": [[1.7966679E12, 99.92093023255813], [1.79666784E12, 100.0], [1.79666772E12, 100.0], [1.79666796E12, 56.0], [1.79666778E12, 100.0], [1.79666766E12, 96.45670995670993]], "isOverall": false, "label": "Guests", "isController": false}], "supportsControllersDiscrimination": false, "granularity": 60000, "maxX": 1.79666796E12, "title": "Active Threads Over Time"}},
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
        data: {"result": {"minY": 2719.5, "minX": 41.0, "maxY": 16324.0, "series": [{"data": [[41.0, 2894.0], [57.0, 4003.071428571429], [56.0, 16291.0], [61.0, 2719.5], [62.0, 3422.0], [68.0, 2974.0], [74.0, 3298.3333333333335], [75.0, 3401.0], [79.0, 5617.5], [80.0, 5195.5], [82.0, 3361.0], [84.0, 4798.0], [85.0, 4782.5], [89.0, 6141.0], [88.0, 16324.0], [93.0, 5362.0], [99.0, 8636.0], [97.0, 8726.0], [96.0, 9009.0], [100.0, 12363.168256721592]], "isOverall": false, "label": "AI request completed", "isController": false}, {"data": [[99.27238014425106, 12199.342808655058]], "isOverall": false, "label": "AI request completed-Aggregated", "isController": false}], "supportsControllersDiscrimination": true, "maxX": 100.0, "title": "Time VS Threads"}},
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
        data : {"result": {"minY": 0.0, "minX": 1.79666766E12, "maxY": 4.9E-324, "series": [{"data": [[1.7966679E12, 0.0], [1.79666784E12, 0.0], [1.79666772E12, 0.0], [1.79666796E12, 0.0], [1.79666778E12, 0.0], [1.79666766E12, 0.0]], "isOverall": false, "label": "Bytes received per second", "isController": false}, {"data": [[1.7966679E12, 0.0], [1.79666784E12, 0.0], [1.79666772E12, 0.0], [1.79666796E12, 0.0], [1.79666778E12, 0.0], [1.79666766E12, 0.0]], "isOverall": false, "label": "Bytes sent per second", "isController": false}], "supportsControllersDiscrimination": false, "granularity": 60000, "maxX": 1.79666796E12, "title": "Bytes Throughput Over Time"}},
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
        data: {"result": {"minY": 10456.008658008646, "minX": 1.79666766E12, "maxY": 16291.0, "series": [{"data": [[1.7966679E12, 14210.002325581389], [1.79666784E12, 13149.426086956535], [1.79666772E12, 11387.572533849128], [1.79666796E12, 16291.0], [1.79666778E12, 12033.823408624236], [1.79666766E12, 10456.008658008646]], "isOverall": false, "label": "AI request completed", "isController": false}], "supportsControllersDiscrimination": true, "granularity": 60000, "maxX": 1.79666796E12, "title": "Response Time Over Time"}},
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
        data: {"result": {"minY": 0.0, "minX": 1.79666766E12, "maxY": 4.9E-324, "series": [{"data": [[1.7966679E12, 0.0], [1.79666784E12, 0.0], [1.79666772E12, 0.0], [1.79666796E12, 0.0], [1.79666778E12, 0.0], [1.79666766E12, 0.0]], "isOverall": false, "label": "AI request completed", "isController": false}], "supportsControllersDiscrimination": true, "granularity": 60000, "maxX": 1.79666796E12, "title": "Latencies Over Time"}},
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
        data: {"result": {"minY": 0.0, "minX": 1.79666766E12, "maxY": 4.9E-324, "series": [{"data": [[1.7966679E12, 0.0], [1.79666784E12, 0.0], [1.79666772E12, 0.0], [1.79666796E12, 0.0], [1.79666778E12, 0.0], [1.79666766E12, 0.0]], "isOverall": false, "label": "AI request completed", "isController": false}], "supportsControllersDiscrimination": true, "granularity": 60000, "maxX": 1.79666796E12, "title": "Connect Time Over Time"}},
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
        data: {"result": {"minY": 2560.0, "minX": 1.79666766E12, "maxY": 28125.0, "series": [{"data": [[1.7966679E12, 27358.0], [1.79666784E12, 28125.0], [1.79666772E12, 18611.0], [1.79666796E12, 16291.0], [1.79666778E12, 27226.0], [1.79666766E12, 16943.0]], "isOverall": false, "label": "Max", "isController": false}, {"data": [[1.7966679E12, 3357.0], [1.79666784E12, 3343.0], [1.79666772E12, 4115.0], [1.79666796E12, 16291.0], [1.79666778E12, 3049.0], [1.79666766E12, 2560.0]], "isOverall": false, "label": "Min", "isController": false}, {"data": [[1.7966679E12, 24830.1], [1.79666784E12, 25079.8], [1.79666772E12, 15338.5], [1.79666796E12, 16291.0], [1.79666778E12, 22951.7], [1.79666766E12, 14483.3]], "isOverall": false, "label": "90th percentile", "isController": false}, {"data": [[1.7966679E12, 26376.38], [1.79666784E12, 27935.579999999998], [1.79666772E12, 17584.74], [1.79666796E12, 16291.0], [1.79666778E12, 25859.65], [1.79666766E12, 16573.31]], "isOverall": false, "label": "99th percentile", "isController": false}, {"data": [[1.7966679E12, 12773.5], [1.79666784E12, 9147.5], [1.79666772E12, 11101.0], [1.79666796E12, 16291.0], [1.79666778E12, 9618.5], [1.79666766E12, 11008.5]], "isOverall": false, "label": "Median", "isController": false}, {"data": [[1.7966679E12, 25219.15], [1.79666784E12, 25977.0], [1.79666772E12, 15977.15], [1.79666796E12, 16291.0], [1.79666778E12, 24321.0], [1.79666766E12, 15476.84999999999]], "isOverall": false, "label": "95th percentile", "isController": false}], "supportsControllersDiscrimination": false, "granularity": 60000, "maxX": 1.79666796E12, "title": "Response Time Percentiles Over Time (successful requests only)"}},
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
    data: {"result": {"minY": 2.0, "minX": 1.0, "maxY": 14479.0, "series": [{"data": [[2.0, 7892.0], [8.0, 11915.0], [9.0, 14479.0], [10.0, 8579.0], [11.0, 10699.0], [12.0, 8911.0], [3.0, 9124.5], [13.0, 11118.0], [14.0, 12471.0], [15.0, 11049.0], [4.0, 11448.0], [1.0, 12873.0], [16.0, 12577.5], [17.0, 9897.5], [18.0, 9030.0], [19.0, 13280.5], [5.0, 9116.0], [20.0, 10183.0], [21.0, 10590.0], [22.0, 13096.0], [23.0, 11633.5], [6.0, 10780.0], [26.0, 11120.0], [7.0, 10812.5]], "isOverall": false, "label": "Successes", "isController": false}, {"data": [[19.0, 3.0], [23.0, 2.0]], "isOverall": false, "label": "Failures", "isController": false}], "supportsControllersDiscrimination": false, "granularity": 1000, "maxX": 26.0, "title": "Response Time Vs Request"}},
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
    data: {"result": {"minY": 0.0, "minX": 1.0, "maxY": 4.9E-324, "series": [{"data": [[2.0, 0.0], [8.0, 0.0], [9.0, 0.0], [10.0, 0.0], [11.0, 0.0], [12.0, 0.0], [3.0, 0.0], [13.0, 0.0], [14.0, 0.0], [15.0, 0.0], [4.0, 0.0], [1.0, 0.0], [16.0, 0.0], [17.0, 0.0], [18.0, 0.0], [19.0, 0.0], [5.0, 0.0], [20.0, 0.0], [21.0, 0.0], [22.0, 0.0], [23.0, 0.0], [6.0, 0.0], [26.0, 0.0], [7.0, 0.0]], "isOverall": false, "label": "Successes", "isController": false}, {"data": [[19.0, 0.0], [23.0, 0.0]], "isOverall": false, "label": "Failures", "isController": false}], "supportsControllersDiscrimination": false, "granularity": 1000, "maxX": 26.0, "title": "Latencies Vs Request"}},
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
        data: {"result": {"minY": 5.516666666666667, "minX": 1.79666766E12, "maxY": 9.366666666666667, "series": [{"data": [[1.7966679E12, 5.516666666666667], [1.79666784E12, 7.666666666666667], [1.79666772E12, 8.616666666666667], [1.79666778E12, 8.116666666666667], [1.79666766E12, 9.366666666666667]], "isOverall": false, "label": "hitsPerSecond", "isController": false}], "supportsControllersDiscrimination": false, "granularity": 60000, "maxX": 1.7966679E12, "title": "Hits Per Second"}},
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
        data: {"result": {"minY": 0.016666666666666666, "minX": 1.79666766E12, "maxY": 8.533333333333333, "series": [{"data": [[1.7966679E12, 7.166666666666667], [1.79666784E12, 7.666666666666667], [1.79666772E12, 8.533333333333333], [1.79666796E12, 0.016666666666666666], [1.79666778E12, 8.1], [1.79666766E12, 7.7]], "isOverall": false, "label": "200", "isController": false}, {"data": [[1.79666772E12, 0.08333333333333333], [1.79666778E12, 0.016666666666666666]], "isOverall": false, "label": "500", "isController": false}], "supportsControllersDiscrimination": false, "granularity": 60000, "maxX": 1.79666796E12, "title": "Codes Per Second"}},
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
        data: {"result": {"minY": 0.016666666666666666, "minX": 1.79666766E12, "maxY": 8.533333333333333, "series": [{"data": [[1.7966679E12, 7.166666666666667], [1.79666784E12, 7.666666666666667], [1.79666772E12, 8.533333333333333], [1.79666796E12, 0.016666666666666666], [1.79666778E12, 8.1], [1.79666766E12, 7.7]], "isOverall": false, "label": "AI request completed-success", "isController": false}, {"data": [[1.79666772E12, 0.08333333333333333], [1.79666778E12, 0.016666666666666666]], "isOverall": false, "label": "AI request completed-failure", "isController": false}], "supportsControllersDiscrimination": true, "granularity": 60000, "maxX": 1.79666796E12, "title": "Transactions Per Second"}},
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
        data: {"result": {"minY": 0.016666666666666666, "minX": 1.79666766E12, "maxY": 8.533333333333333, "series": [{"data": [[1.7966679E12, 7.166666666666667], [1.79666784E12, 7.666666666666667], [1.79666772E12, 8.533333333333333], [1.79666796E12, 0.016666666666666666], [1.79666778E12, 8.1], [1.79666766E12, 7.7]], "isOverall": false, "label": "Transaction-success", "isController": false}, {"data": [[1.79666772E12, 0.08333333333333333], [1.79666778E12, 0.016666666666666666]], "isOverall": false, "label": "Transaction-failure", "isController": false}], "supportsControllersDiscrimination": true, "granularity": 60000, "maxX": 1.79666796E12, "title": "Total Transactions Per Second"}},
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

