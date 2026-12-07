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
        data: {"result": {"minY": 2548.0, "minX": 0.0, "maxY": 28743.0, "series": [{"data": [[0.0, 2548.0], [0.1, 2548.0], [0.2, 2654.0], [0.3, 2755.0], [0.4, 2768.0], [0.5, 2777.0], [0.6, 2777.0], [0.7, 3730.0], [0.8, 3974.0], [0.9, 3987.0], [1.0, 4828.0], [1.1, 4828.0], [1.2, 4899.0], [1.3, 5114.0], [1.4, 5124.0], [1.5, 5132.0], [1.6, 5306.0], [1.7, 5343.0], [1.8, 5375.0], [1.9, 5496.0], [2.0, 5519.0], [2.1, 5519.0], [2.2, 5541.0], [2.3, 5548.0], [2.4, 5577.0], [2.5, 5629.0], [2.6, 5658.0], [2.7, 5680.0], [2.8, 5713.0], [2.9, 5769.0], [3.0, 5775.0], [3.1, 5775.0], [3.2, 5781.0], [3.3, 5817.0], [3.4, 5847.0], [3.5, 5868.0], [3.6, 5955.0], [3.7, 5956.0], [3.8, 5963.0], [3.9, 5969.0], [4.0, 6039.0], [4.1, 6112.0], [4.2, 6112.0], [4.3, 6121.0], [4.4, 6178.0], [4.5, 6226.0], [4.6, 6301.0], [4.7, 6303.0], [4.8, 6328.0], [4.9, 6364.0], [5.0, 6371.0], [5.1, 6380.0], [5.2, 6380.0], [5.3, 6383.0], [5.4, 6423.0], [5.5, 6429.0], [5.6, 6469.0], [5.7, 6488.0], [5.8, 6492.0], [5.9, 6508.0], [6.0, 6511.0], [6.1, 6513.0], [6.2, 6513.0], [6.3, 6518.0], [6.4, 6527.0], [6.5, 6528.0], [6.6, 6528.0], [6.7, 6535.0], [6.8, 6536.0], [6.9, 6537.0], [7.0, 6542.0], [7.1, 6556.0], [7.2, 6560.0], [7.3, 6560.0], [7.4, 6563.0], [7.5, 6570.0], [7.6, 6578.0], [7.7, 6586.0], [7.8, 6591.0], [7.9, 6594.0], [8.0, 6606.0], [8.1, 6610.0], [8.2, 6616.0], [8.3, 6616.0], [8.4, 6630.0], [8.5, 6631.0], [8.6, 6633.0], [8.7, 6649.0], [8.8, 6657.0], [8.9, 6662.0], [9.0, 6682.0], [9.1, 6684.0], [9.2, 6691.0], [9.3, 6691.0], [9.4, 6695.0], [9.5, 6726.0], [9.6, 6733.0], [9.7, 6733.0], [9.8, 6737.0], [9.9, 6741.0], [10.0, 6745.0], [10.1, 6753.0], [10.2, 6757.0], [10.3, 6761.0], [10.4, 6761.0], [10.5, 6766.0], [10.6, 6778.0], [10.7, 6788.0], [10.8, 6789.0], [10.9, 6790.0], [11.0, 6805.0], [11.1, 6809.0], [11.2, 6809.0], [11.3, 6810.0], [11.4, 6810.0], [11.5, 6819.0], [11.6, 6827.0], [11.7, 6828.0], [11.8, 6833.0], [11.9, 6853.0], [12.0, 6855.0], [12.1, 6858.0], [12.2, 6859.0], [12.3, 6869.0], [12.4, 6869.0], [12.5, 6873.0], [12.6, 6882.0], [12.7, 6886.0], [12.8, 6904.0], [12.9, 6932.0], [13.0, 6951.0], [13.1, 6958.0], [13.2, 7134.0], [13.3, 7140.0], [13.4, 7170.0], [13.5, 7170.0], [13.6, 7176.0], [13.7, 7194.0], [13.8, 7233.0], [13.9, 7291.0], [14.0, 7302.0], [14.1, 7313.0], [14.2, 7318.0], [14.3, 7347.0], [14.4, 7364.0], [14.5, 7364.0], [14.6, 7395.0], [14.7, 7404.0], [14.8, 7588.0], [14.9, 7613.0], [15.0, 7614.0], [15.1, 7616.0], [15.2, 7630.0], [15.3, 7665.0], [15.4, 7681.0], [15.5, 7681.0], [15.6, 7749.0], [15.7, 7759.0], [15.8, 7776.0], [15.9, 7781.0], [16.0, 7788.0], [16.1, 7852.0], [16.2, 7856.0], [16.3, 7860.0], [16.4, 7865.0], [16.5, 7865.0], [16.6, 7866.0], [16.7, 7866.0], [16.8, 7869.0], [16.9, 7872.0], [17.0, 7873.0], [17.1, 7882.0], [17.2, 7883.0], [17.3, 7915.0], [17.4, 7919.0], [17.5, 7920.0], [17.6, 7920.0], [17.7, 7921.0], [17.8, 7923.0], [17.9, 7924.0], [18.0, 7927.0], [18.1, 7931.0], [18.2, 7938.0], [18.3, 7943.0], [18.4, 7948.0], [18.5, 7949.0], [18.6, 7949.0], [18.7, 7961.0], [18.8, 7967.0], [18.9, 7968.0], [19.0, 7974.0], [19.1, 7976.0], [19.2, 7994.0], [19.3, 8008.0], [19.4, 8008.0], [19.5, 8031.0], [19.6, 8031.0], [19.7, 8045.0], [19.8, 8050.0], [19.9, 8054.0], [20.0, 8063.0], [20.1, 8073.0], [20.2, 8073.0], [20.3, 8095.0], [20.4, 8096.0], [20.5, 8103.0], [20.6, 8105.0], [20.7, 8105.0], [20.8, 8117.0], [20.9, 8119.0], [21.0, 8125.0], [21.1, 8127.0], [21.2, 8133.0], [21.3, 8134.0], [21.4, 8146.0], [21.5, 8147.0], [21.6, 8149.0], [21.7, 8149.0], [21.8, 8152.0], [21.9, 8155.0], [22.0, 8179.0], [22.1, 8184.0], [22.2, 8186.0], [22.3, 8191.0], [22.4, 8194.0], [22.5, 8211.0], [22.6, 8214.0], [22.7, 8214.0], [22.8, 8219.0], [22.9, 8233.0], [23.0, 8260.0], [23.1, 8267.0], [23.2, 8288.0], [23.3, 8292.0], [23.4, 8297.0], [23.5, 8300.0], [23.6, 8314.0], [23.7, 8315.0], [23.8, 8315.0], [23.9, 8317.0], [24.0, 8325.0], [24.1, 8326.0], [24.2, 8330.0], [24.3, 8361.0], [24.4, 8365.0], [24.5, 8368.0], [24.6, 8372.0], [24.7, 8385.0], [24.8, 8385.0], [24.9, 8410.0], [25.0, 8419.0], [25.1, 8449.0], [25.2, 8464.0], [25.3, 8489.0], [25.4, 8501.0], [25.5, 8511.0], [25.6, 8512.0], [25.7, 8515.0], [25.8, 8515.0], [25.9, 8536.0], [26.0, 8537.0], [26.1, 8543.0], [26.2, 8549.0], [26.3, 8564.0], [26.4, 8569.0], [26.5, 8600.0], [26.6, 8641.0], [26.7, 8649.0], [26.8, 8721.0], [26.9, 8721.0], [27.0, 8778.0], [27.1, 8811.0], [27.2, 8845.0], [27.3, 8858.0], [27.4, 8870.0], [27.5, 8872.0], [27.6, 8886.0], [27.7, 8886.0], [27.8, 8918.0], [27.9, 8918.0], [28.0, 8942.0], [28.1, 8954.0], [28.2, 8972.0], [28.3, 8980.0], [28.4, 9012.0], [28.5, 9022.0], [28.6, 9042.0], [28.7, 9057.0], [28.8, 9063.0], [28.9, 9063.0], [29.0, 9069.0], [29.1, 9084.0], [29.2, 9095.0], [29.3, 9096.0], [29.4, 9134.0], [29.5, 9145.0], [29.6, 9146.0], [29.7, 9149.0], [29.8, 9171.0], [29.9, 9171.0], [30.0, 9175.0], [30.1, 9175.0], [30.2, 9176.0], [30.3, 9180.0], [30.4, 9180.0], [30.5, 9184.0], [30.6, 9188.0], [30.7, 9192.0], [30.8, 9204.0], [30.9, 9216.0], [31.0, 9216.0], [31.1, 9217.0], [31.2, 9219.0], [31.3, 9224.0], [31.4, 9225.0], [31.5, 9231.0], [31.6, 9236.0], [31.7, 9241.0], [31.8, 9247.0], [31.9, 9248.0], [32.0, 9248.0], [32.1, 9250.0], [32.2, 9256.0], [32.3, 9257.0], [32.4, 9259.0], [32.5, 9259.0], [32.6, 9269.0], [32.7, 9299.0], [32.8, 9299.0], [32.9, 9328.0], [33.0, 9328.0], [33.1, 9345.0], [33.2, 9353.0], [33.3, 9356.0], [33.4, 9364.0], [33.5, 9373.0], [33.6, 9382.0], [33.7, 9414.0], [33.8, 9437.0], [33.9, 9447.0], [34.0, 9451.0], [34.1, 9451.0], [34.2, 9470.0], [34.3, 9493.0], [34.4, 9500.0], [34.5, 9501.0], [34.6, 9507.0], [34.7, 9512.0], [34.8, 9515.0], [34.9, 9549.0], [35.0, 9599.0], [35.1, 9599.0], [35.2, 9607.0], [35.3, 9624.0], [35.4, 9631.0], [35.5, 9649.0], [35.6, 9655.0], [35.7, 9675.0], [35.8, 9679.0], [35.9, 9694.0], [36.0, 9706.0], [36.1, 9706.0], [36.2, 9720.0], [36.3, 9740.0], [36.4, 9744.0], [36.5, 9775.0], [36.6, 9822.0], [36.7, 9826.0], [36.8, 9829.0], [36.9, 9830.0], [37.0, 9863.0], [37.1, 9881.0], [37.2, 9881.0], [37.3, 9886.0], [37.4, 9898.0], [37.5, 9898.0], [37.6, 9929.0], [37.7, 9932.0], [37.8, 9934.0], [37.9, 9941.0], [38.0, 9944.0], [38.1, 9954.0], [38.2, 9954.0], [38.3, 9969.0], [38.4, 9977.0], [38.5, 9987.0], [38.6, 9989.0], [38.7, 9993.0], [38.8, 9997.0], [38.9, 10001.0], [39.0, 10011.0], [39.1, 10028.0], [39.2, 10028.0], [39.3, 10031.0], [39.4, 10034.0], [39.5, 10040.0], [39.6, 10041.0], [39.7, 10082.0], [39.8, 10087.0], [39.9, 10121.0], [40.0, 10122.0], [40.1, 10125.0], [40.2, 10137.0], [40.3, 10137.0], [40.4, 10141.0], [40.5, 10147.0], [40.6, 10184.0], [40.7, 10188.0], [40.8, 10197.0], [40.9, 10218.0], [41.0, 10233.0], [41.1, 10245.0], [41.2, 10249.0], [41.3, 10249.0], [41.4, 10264.0], [41.5, 10270.0], [41.6, 10285.0], [41.7, 10308.0], [41.8, 10390.0], [41.9, 10393.0], [42.0, 10433.0], [42.1, 10433.0], [42.2, 10453.0], [42.3, 10453.0], [42.4, 10465.0], [42.5, 10480.0], [42.6, 10483.0], [42.7, 10487.0], [42.8, 10525.0], [42.9, 10543.0], [43.0, 10554.0], [43.1, 10578.0], [43.2, 10599.0], [43.3, 10599.0], [43.4, 10599.0], [43.5, 10602.0], [43.6, 10649.0], [43.7, 10666.0], [43.8, 10677.0], [43.9, 10683.0], [44.0, 10684.0], [44.1, 10694.0], [44.2, 10700.0], [44.3, 10701.0], [44.4, 10701.0], [44.5, 10703.0], [44.6, 10712.0], [44.7, 10719.0], [44.8, 10734.0], [44.9, 10737.0], [45.0, 10742.0], [45.1, 10747.0], [45.2, 10748.0], [45.3, 10755.0], [45.4, 10755.0], [45.5, 10757.0], [45.6, 10759.0], [45.7, 10762.0], [45.8, 10777.0], [45.9, 10792.0], [46.0, 10804.0], [46.1, 10807.0], [46.2, 10821.0], [46.3, 10824.0], [46.4, 10824.0], [46.5, 10824.0], [46.6, 10828.0], [46.7, 10828.0], [46.8, 10837.0], [46.9, 10844.0], [47.0, 10858.0], [47.1, 10862.0], [47.2, 10870.0], [47.3, 10872.0], [47.4, 10875.0], [47.5, 10875.0], [47.6, 10877.0], [47.7, 10891.0], [47.8, 10906.0], [47.9, 10917.0], [48.0, 10951.0], [48.1, 10965.0], [48.2, 10970.0], [48.3, 11061.0], [48.4, 11105.0], [48.5, 11105.0], [48.6, 11117.0], [48.7, 11119.0], [48.8, 11124.0], [48.9, 11124.0], [49.0, 11133.0], [49.1, 11158.0], [49.2, 11167.0], [49.3, 11167.0], [49.4, 11174.0], [49.5, 11174.0], [49.6, 11183.0], [49.7, 11208.0], [49.8, 11253.0], [49.9, 11278.0], [50.0, 11285.0], [50.1, 11292.0], [50.2, 11344.0], [50.3, 11361.0], [50.4, 11363.0], [50.5, 11429.0], [50.6, 11429.0], [50.7, 11431.0], [50.8, 11448.0], [50.9, 11456.0], [51.0, 11456.0], [51.1, 11473.0], [51.2, 11473.0], [51.3, 11495.0], [51.4, 11522.0], [51.5, 11539.0], [51.6, 11539.0], [51.7, 11540.0], [51.8, 11557.0], [51.9, 11585.0], [52.0, 11592.0], [52.1, 11605.0], [52.2, 11606.0], [52.3, 11615.0], [52.4, 11617.0], [52.5, 11621.0], [52.6, 11621.0], [52.7, 11627.0], [52.8, 11636.0], [52.9, 11643.0], [53.0, 11666.0], [53.1, 11670.0], [53.2, 11676.0], [53.3, 11701.0], [53.4, 11729.0], [53.5, 11743.0], [53.6, 11767.0], [53.7, 11767.0], [53.8, 11796.0], [53.9, 11800.0], [54.0, 11809.0], [54.1, 11825.0], [54.2, 11831.0], [54.3, 11841.0], [54.4, 11854.0], [54.5, 11859.0], [54.6, 11880.0], [54.7, 11880.0], [54.8, 11898.0], [54.9, 11899.0], [55.0, 11909.0], [55.1, 11930.0], [55.2, 11930.0], [55.3, 11946.0], [55.4, 11954.0], [55.5, 11966.0], [55.6, 11967.0], [55.7, 11967.0], [55.8, 11993.0], [55.9, 12001.0], [56.0, 12007.0], [56.1, 12049.0], [56.2, 12113.0], [56.3, 12122.0], [56.4, 12132.0], [56.5, 12133.0], [56.6, 12154.0], [56.7, 12159.0], [56.8, 12159.0], [56.9, 12164.0], [57.0, 12178.0], [57.1, 12203.0], [57.2, 12225.0], [57.3, 12225.0], [57.4, 12246.0], [57.5, 12256.0], [57.6, 12263.0], [57.7, 12293.0], [57.8, 12293.0], [57.9, 12293.0], [58.0, 12310.0], [58.1, 12312.0], [58.2, 12316.0], [58.3, 12316.0], [58.4, 12326.0], [58.5, 12327.0], [58.6, 12368.0], [58.7, 12386.0], [58.8, 12386.0], [58.9, 12396.0], [59.0, 12407.0], [59.1, 12455.0], [59.2, 12456.0], [59.3, 12463.0], [59.4, 12506.0], [59.5, 12513.0], [59.6, 12526.0], [59.7, 12527.0], [59.8, 12527.0], [59.9, 12532.0], [60.0, 12548.0], [60.1, 12551.0], [60.2, 12560.0], [60.3, 12568.0], [60.4, 12581.0], [60.5, 12610.0], [60.6, 12620.0], [60.7, 12637.0], [60.8, 12659.0], [60.9, 12659.0], [61.0, 12667.0], [61.1, 12673.0], [61.2, 12675.0], [61.3, 12685.0], [61.4, 12689.0], [61.5, 12708.0], [61.6, 12726.0], [61.7, 12739.0], [61.8, 12756.0], [61.9, 12756.0], [62.0, 12757.0], [62.1, 12759.0], [62.2, 12780.0], [62.3, 12785.0], [62.4, 12813.0], [62.5, 12820.0], [62.6, 12836.0], [62.7, 12839.0], [62.8, 12845.0], [62.9, 12845.0], [63.0, 12871.0], [63.1, 12874.0], [63.2, 12884.0], [63.3, 12909.0], [63.4, 12960.0], [63.5, 12962.0], [63.6, 12966.0], [63.7, 12976.0], [63.8, 12981.0], [63.9, 12986.0], [64.0, 12986.0], [64.1, 12994.0], [64.2, 12996.0], [64.3, 13008.0], [64.4, 13024.0], [64.5, 13029.0], [64.6, 13033.0], [64.7, 13057.0], [64.8, 13058.0], [64.9, 13076.0], [65.0, 13076.0], [65.1, 13094.0], [65.2, 13098.0], [65.3, 13107.0], [65.4, 13108.0], [65.5, 13128.0], [65.6, 13131.0], [65.7, 13136.0], [65.8, 13152.0], [65.9, 13152.0], [66.0, 13152.0], [66.1, 13166.0], [66.2, 13178.0], [66.3, 13214.0], [66.4, 13217.0], [66.5, 13226.0], [66.6, 13230.0], [66.7, 13237.0], [66.8, 13238.0], [66.9, 13238.0], [67.0, 13240.0], [67.1, 13240.0], [67.2, 13251.0], [67.3, 13264.0], [67.4, 13286.0], [67.5, 13289.0], [67.6, 13310.0], [67.7, 13336.0], [67.8, 13340.0], [67.9, 13341.0], [68.0, 13358.0], [68.1, 13358.0], [68.2, 13384.0], [68.3, 13389.0], [68.4, 13401.0], [68.5, 13427.0], [68.6, 13427.0], [68.7, 13429.0], [68.8, 13431.0], [68.9, 13436.0], [69.0, 13437.0], [69.1, 13437.0], [69.2, 13438.0], [69.3, 13439.0], [69.4, 13452.0], [69.5, 13454.0], [69.6, 13456.0], [69.7, 13460.0], [69.8, 13474.0], [69.9, 13480.0], [70.0, 13488.0], [70.1, 13491.0], [70.2, 13491.0], [70.3, 13499.0], [70.4, 13513.0], [70.5, 13525.0], [70.6, 13527.0], [70.7, 13530.0], [70.8, 13534.0], [70.9, 13539.0], [71.0, 13573.0], [71.1, 13592.0], [71.2, 13592.0], [71.3, 13602.0], [71.4, 13608.0], [71.5, 13609.0], [71.6, 13611.0], [71.7, 13615.0], [71.8, 13624.0], [71.9, 13642.0], [72.0, 13642.0], [72.1, 13647.0], [72.2, 13647.0], [72.3, 13699.0], [72.4, 13705.0], [72.5, 13722.0], [72.6, 13733.0], [72.7, 13763.0], [72.8, 13765.0], [72.9, 13801.0], [73.0, 13838.0], [73.1, 13857.0], [73.2, 13857.0], [73.3, 13875.0], [73.4, 13920.0], [73.5, 13923.0], [73.6, 13937.0], [73.7, 13937.0], [73.8, 13941.0], [73.9, 13979.0], [74.0, 13987.0], [74.1, 13992.0], [74.2, 14028.0], [74.3, 14028.0], [74.4, 14056.0], [74.5, 14098.0], [74.6, 14101.0], [74.7, 14214.0], [74.8, 14241.0], [74.9, 14304.0], [75.0, 14320.0], [75.1, 14321.0], [75.2, 14344.0], [75.3, 14344.0], [75.4, 14353.0], [75.5, 14354.0], [75.6, 14368.0], [75.7, 14415.0], [75.8, 14447.0], [75.9, 14462.0], [76.0, 14465.0], [76.1, 14469.0], [76.2, 14489.0], [76.3, 14489.0], [76.4, 14519.0], [76.5, 14520.0], [76.6, 14562.0], [76.7, 14575.0], [76.8, 14628.0], [76.9, 14660.0], [77.0, 14666.0], [77.1, 14727.0], [77.2, 14854.0], [77.3, 14917.0], [77.4, 14917.0], [77.5, 14970.0], [77.6, 14997.0], [77.7, 15003.0], [77.8, 15003.0], [77.9, 15061.0], [78.0, 15077.0], [78.1, 15083.0], [78.2, 15125.0], [78.3, 15209.0], [78.4, 15209.0], [78.5, 15246.0], [78.6, 15261.0], [78.7, 15347.0], [78.8, 15352.0], [78.9, 15424.0], [79.0, 15431.0], [79.1, 15431.0], [79.2, 15436.0], [79.3, 15442.0], [79.4, 15442.0], [79.5, 15460.0], [79.6, 15471.0], [79.7, 15491.0], [79.8, 15560.0], [79.9, 15569.0], [80.0, 15572.0], [80.1, 15575.0], [80.2, 15586.0], [80.3, 15616.0], [80.4, 15617.0], [80.5, 15617.0], [80.6, 15632.0], [80.7, 15633.0], [80.8, 15639.0], [80.9, 15664.0], [81.0, 15701.0], [81.1, 15712.0], [81.2, 15728.0], [81.3, 15756.0], [81.4, 15812.0], [81.5, 15812.0], [81.6, 15815.0], [81.7, 15825.0], [81.8, 15842.0], [81.9, 15855.0], [82.0, 15863.0], [82.1, 15882.0], [82.2, 15896.0], [82.3, 15901.0], [82.4, 15901.0], [82.5, 15901.0], [82.6, 15919.0], [82.7, 15921.0], [82.8, 15932.0], [82.9, 15968.0], [83.0, 15979.0], [83.1, 16056.0], [83.2, 16093.0], [83.3, 16269.0], [83.4, 16313.0], [83.5, 16520.0], [83.6, 16520.0], [83.7, 16562.0], [83.8, 16574.0], [83.9, 16608.0], [84.0, 16654.0], [84.1, 16666.0], [84.2, 16683.0], [84.3, 16689.0], [84.4, 16786.0], [84.5, 16817.0], [84.6, 16817.0], [84.7, 16836.0], [84.8, 16868.0], [84.9, 16899.0], [85.0, 16920.0], [85.1, 17134.0], [85.2, 17178.0], [85.3, 17240.0], [85.4, 17298.0], [85.5, 17612.0], [85.6, 17612.0], [85.7, 17623.0], [85.8, 17684.0], [85.9, 17713.0], [86.0, 17809.0], [86.1, 18039.0], [86.2, 18063.0], [86.3, 18106.0], [86.4, 18126.0], [86.5, 18283.0], [86.6, 18283.0], [86.7, 18429.0], [86.8, 18439.0], [86.9, 18443.0], [87.0, 18517.0], [87.1, 18536.0], [87.2, 18550.0], [87.3, 18586.0], [87.4, 18699.0], [87.5, 18788.0], [87.6, 18922.0], [87.7, 18922.0], [87.8, 18996.0], [87.9, 19097.0], [88.0, 19139.0], [88.1, 19206.0], [88.2, 19251.0], [88.3, 19290.0], [88.4, 19292.0], [88.5, 19360.0], [88.6, 19409.0], [88.7, 19409.0], [88.8, 19493.0], [88.9, 19551.0], [89.0, 19951.0], [89.1, 20191.0], [89.2, 20754.0], [89.3, 20866.0], [89.4, 20871.0], [89.5, 20882.0], [89.6, 20910.0], [89.7, 20910.0], [89.8, 21093.0], [89.9, 21185.0], [90.0, 21229.0], [90.1, 21299.0], [90.2, 21471.0], [90.3, 21493.0], [90.4, 21572.0], [90.5, 21632.0], [90.6, 21634.0], [90.7, 21662.0], [90.8, 21662.0], [90.9, 21675.0], [91.0, 21692.0], [91.1, 21705.0], [91.2, 21777.0], [91.3, 21840.0], [91.4, 21874.0], [91.5, 21903.0], [91.6, 22053.0], [91.7, 22107.0], [91.8, 22107.0], [91.9, 22169.0], [92.0, 22210.0], [92.1, 22304.0], [92.2, 22428.0], [92.3, 22474.0], [92.4, 22479.0], [92.5, 22551.0], [92.6, 22926.0], [92.7, 22996.0], [92.8, 22996.0], [92.9, 23058.0], [93.0, 23105.0], [93.1, 23541.0], [93.2, 23573.0], [93.3, 23684.0], [93.4, 23688.0], [93.5, 23690.0], [93.6, 23716.0], [93.7, 23748.0], [93.8, 24085.0], [93.9, 24085.0], [94.0, 24094.0], [94.1, 24098.0], [94.2, 24100.0], [94.3, 24105.0], [94.4, 24147.0], [94.5, 24201.0], [94.6, 24215.0], [94.7, 24217.0], [94.8, 24380.0], [94.9, 24380.0], [95.0, 24821.0], [95.1, 25042.0], [95.2, 25166.0], [95.3, 25174.0], [95.4, 25179.0], [95.5, 25225.0], [95.6, 25272.0], [95.7, 25319.0], [95.8, 25440.0], [95.9, 25440.0], [96.0, 25558.0], [96.1, 25613.0], [96.2, 25732.0], [96.3, 25984.0], [96.4, 26096.0], [96.5, 26230.0], [96.6, 26442.0], [96.7, 26448.0], [96.8, 26569.0], [96.9, 26681.0], [97.0, 26681.0], [97.1, 26711.0], [97.2, 26745.0], [97.3, 26768.0], [97.4, 26778.0], [97.5, 26830.0], [97.6, 26833.0], [97.7, 26886.0], [97.8, 26892.0], [97.9, 26905.0], [98.0, 26905.0], [98.1, 26941.0], [98.2, 26976.0], [98.3, 27004.0], [98.4, 27013.0], [98.5, 27030.0], [98.6, 27096.0], [98.7, 27115.0], [98.8, 27131.0], [98.9, 27157.0], [99.0, 27157.0], [99.1, 27175.0], [99.2, 27639.0], [99.3, 27715.0], [99.4, 27732.0], [99.5, 27851.0], [99.6, 27867.0], [99.7, 28028.0], [99.8, 28030.0], [99.9, 28743.0], [100.0, 28743.0]], "isOverall": false, "label": "AI request completed", "isController": false}], "supportsControllersDiscrimination": true, "maxX": 100.0, "title": "Response Time Percentiles"}},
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
        data: {"result": {"minY": 1.0, "minX": 2500.0, "maxY": 19.0, "series": [{"data": [[2500.0, 1.0], [2600.0, 1.0], [2700.0, 4.0], [3700.0, 1.0], [3900.0, 2.0], [4800.0, 2.0], [5100.0, 3.0], [5300.0, 3.0], [5500.0, 4.0], [5600.0, 3.0], [5400.0, 1.0], [5700.0, 4.0], [5800.0, 3.0], [5900.0, 4.0], [6000.0, 1.0], [6100.0, 3.0], [6300.0, 7.0], [6200.0, 1.0], [6500.0, 19.0], [6400.0, 5.0], [6600.0, 13.0], [6800.0, 16.0], [6700.0, 14.0], [6900.0, 4.0], [7100.0, 5.0], [7300.0, 6.0], [7200.0, 2.0], [7400.0, 1.0], [7600.0, 6.0], [7500.0, 1.0], [7800.0, 11.0], [7900.0, 18.0], [7700.0, 5.0], [8100.0, 18.0], [8000.0, 11.0], [8300.0, 12.0], [8600.0, 3.0], [8700.0, 2.0], [8500.0, 10.0], [8200.0, 9.0], [8400.0, 5.0], [9100.0, 13.0], [9200.0, 19.0], [8800.0, 7.0], [8900.0, 5.0], [9000.0, 9.0], [9500.0, 7.0], [9600.0, 8.0], [9400.0, 6.0], [9700.0, 5.0], [9300.0, 7.0], [9900.0, 12.0], [9800.0, 9.0], [10200.0, 7.0], [10100.0, 9.0], [10000.0, 9.0], [10300.0, 3.0], [10500.0, 6.0], [10400.0, 7.0], [10700.0, 16.0], [10600.0, 7.0], [11200.0, 5.0], [11100.0, 11.0], [10900.0, 5.0], [10800.0, 16.0], [11000.0, 1.0], [11600.0, 11.0], [11300.0, 3.0], [11400.0, 8.0], [11700.0, 5.0], [11500.0, 6.0], [11900.0, 8.0], [12000.0, 3.0], [12200.0, 8.0], [12100.0, 8.0], [11800.0, 10.0], [12500.0, 10.0], [12600.0, 9.0], [12700.0, 8.0], [12400.0, 4.0], [12300.0, 9.0], [12900.0, 9.0], [13000.0, 9.0], [12800.0, 8.0], [13100.0, 9.0], [13300.0, 7.0], [13200.0, 12.0], [13400.0, 18.0], [13500.0, 8.0], [13600.0, 10.0], [13700.0, 5.0], [13800.0, 4.0], [14300.0, 7.0], [13900.0, 8.0], [14100.0, 1.0], [14200.0, 2.0], [14000.0, 3.0], [14500.0, 4.0], [14400.0, 6.0], [14600.0, 3.0], [14700.0, 1.0], [14800.0, 1.0], [15300.0, 2.0], [15000.0, 5.0], [15200.0, 3.0], [14900.0, 3.0], [15100.0, 1.0], [15400.0, 8.0], [15800.0, 8.0], [15500.0, 5.0], [15600.0, 6.0], [15700.0, 4.0], [15900.0, 7.0], [16000.0, 2.0], [16300.0, 1.0], [16200.0, 1.0], [16600.0, 5.0], [16800.0, 4.0], [17200.0, 2.0], [17600.0, 3.0], [18400.0, 3.0], [18200.0, 1.0], [18000.0, 2.0], [17800.0, 1.0], [19200.0, 4.0], [18600.0, 1.0], [19400.0, 2.0], [19000.0, 1.0], [21200.0, 2.0], [21400.0, 2.0], [20800.0, 3.0], [21000.0, 1.0], [21800.0, 2.0], [21600.0, 5.0], [22000.0, 1.0], [22400.0, 3.0], [22200.0, 1.0], [23000.0, 1.0], [23600.0, 3.0], [24000.0, 3.0], [24200.0, 3.0], [24800.0, 1.0], [25200.0, 2.0], [25000.0, 1.0], [25400.0, 1.0], [25600.0, 1.0], [26200.0, 1.0], [26000.0, 1.0], [26600.0, 1.0], [26400.0, 2.0], [27000.0, 4.0], [26800.0, 4.0], [27600.0, 1.0], [28000.0, 2.0], [27800.0, 2.0], [16700.0, 1.0], [16500.0, 3.0], [16900.0, 1.0], [17100.0, 2.0], [18100.0, 2.0], [17700.0, 1.0], [18500.0, 4.0], [18900.0, 2.0], [18700.0, 1.0], [19100.0, 1.0], [19300.0, 1.0], [19900.0, 1.0], [20100.0, 1.0], [19500.0, 1.0], [21500.0, 1.0], [20900.0, 1.0], [21100.0, 1.0], [20700.0, 1.0], [22300.0, 1.0], [21700.0, 2.0], [21900.0, 1.0], [22500.0, 1.0], [22100.0, 2.0], [23100.0, 1.0], [22900.0, 2.0], [23500.0, 2.0], [23700.0, 2.0], [24100.0, 3.0], [24300.0, 1.0], [25100.0, 3.0], [25300.0, 1.0], [25500.0, 1.0], [25900.0, 1.0], [25700.0, 1.0], [26500.0, 1.0], [26900.0, 3.0], [26700.0, 4.0], [27100.0, 4.0], [27700.0, 2.0], [28700.0, 1.0]], "isOverall": false, "label": "AI request completed", "isController": false}], "supportsControllersDiscrimination": true, "granularity": 100, "maxX": 28700.0, "title": "Response Time Distribution"}},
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
        data: {"result": {"minY": 903.0, "minX": 2.0, "ticks": [[0, "Requests having \nresponse time <= 500ms"], [1, "Requests having \nresponse time > 500ms and <= 1,500ms"], [2, "Requests having \nresponse time > 1,500ms"], [3, "Requests in error"]], "maxY": 903.0, "series": [{"data": [], "color": "#9ACD32", "isOverall": false, "label": "Requests having \nresponse time <= 500ms", "isController": false}, {"data": [], "color": "yellow", "isOverall": false, "label": "Requests having \nresponse time > 500ms and <= 1,500ms", "isController": false}, {"data": [[2.0, 903.0]], "color": "orange", "isOverall": false, "label": "Requests having \nresponse time > 1,500ms", "isController": false}, {"data": [], "color": "#FF6347", "isOverall": false, "label": "Requests in error", "isController": false}], "supportsControllersDiscrimination": false, "maxX": 2.0, "title": "Synthetic Response Times Distribution"}},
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
        data: {"result": {"minY": 95.48245614035088, "minX": 1.79666994E12, "maxY": 100.0, "series": [{"data": [[1.79666994E12, 97.49009900990099], [1.79667006E12, 95.48245614035088], [1.79667E12, 100.0]], "isOverall": false, "label": "Guests", "isController": false}], "supportsControllersDiscrimination": false, "granularity": 60000, "maxX": 1.79667006E12, "title": "Active Threads Over Time"}},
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
        data: {"result": {"minY": 2713.1666666666665, "minX": 43.0, "maxY": 12773.744431418516, "series": [{"data": [[43.0, 2713.1666666666665], [47.0, 6630.0], [55.0, 3980.5], [56.0, 6545.25], [57.0, 6631.0], [61.0, 6542.0], [63.0, 6570.0], [62.0, 6556.0], [67.0, 5123.333333333333], [66.0, 6531.0], [65.0, 6560.0], [64.0, 6508.0], [68.0, 5306.0], [69.0, 5359.0], [71.0, 5385.75], [72.0, 6348.5], [78.0, 5775.0], [79.0, 6141.5], [80.0, 5868.0], [84.0, 5781.0], [85.0, 5884.333333333333], [86.0, 5847.0], [87.0, 5583.333333333333], [99.0, 6613.0], [97.0, 7082.0], [100.0, 12773.744431418516]], "isOverall": false, "label": "AI request completed", "isController": false}, {"data": [[98.30675526024369, 12375.50166112958]], "isOverall": false, "label": "AI request completed-Aggregated", "isController": false}], "supportsControllersDiscrimination": true, "maxX": 100.0, "title": "Time VS Threads"}},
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
        data : {"result": {"minY": 0.0, "minX": 1.79666994E12, "maxY": 4.9E-324, "series": [{"data": [[1.79666994E12, 0.0], [1.79667006E12, 0.0], [1.79667E12, 0.0]], "isOverall": false, "label": "Bytes received per second", "isController": false}, {"data": [[1.79666994E12, 0.0], [1.79667006E12, 0.0], [1.79667E12, 0.0]], "isOverall": false, "label": "Bytes sent per second", "isController": false}], "supportsControllersDiscrimination": false, "granularity": 60000, "maxX": 1.79667006E12, "title": "Bytes Throughput Over Time"}},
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
        data: {"result": {"minY": 6983.71052631579, "minX": 1.79666994E12, "maxY": 16188.612987012993, "series": [{"data": [[1.79666994E12, 10263.165841584156], [1.79667006E12, 6983.71052631579], [1.79667E12, 16188.612987012993]], "isOverall": false, "label": "AI request completed", "isController": false}], "supportsControllersDiscrimination": true, "granularity": 60000, "maxX": 1.79667006E12, "title": "Response Time Over Time"}},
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
        data: {"result": {"minY": 0.0, "minX": 1.79666994E12, "maxY": 4.9E-324, "series": [{"data": [[1.79666994E12, 0.0], [1.79667006E12, 0.0], [1.79667E12, 0.0]], "isOverall": false, "label": "AI request completed", "isController": false}], "supportsControllersDiscrimination": true, "granularity": 60000, "maxX": 1.79667006E12, "title": "Latencies Over Time"}},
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
        data: {"result": {"minY": 0.0, "minX": 1.79666994E12, "maxY": 4.9E-324, "series": [{"data": [[1.79666994E12, 0.0], [1.79667006E12, 0.0], [1.79667E12, 0.0]], "isOverall": false, "label": "AI request completed", "isController": false}], "supportsControllersDiscrimination": true, "granularity": 60000, "maxX": 1.79667006E12, "title": "Connect Time Over Time"}},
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
        data: {"result": {"minY": 2548.0, "minX": 1.79666994E12, "maxY": 28743.0, "series": [{"data": [[1.79666994E12, 16836.0], [1.79667006E12, 9269.0], [1.79667E12, 28743.0]], "isOverall": false, "label": "Max", "isController": false}, {"data": [[1.79666994E12, 2548.0], [1.79667006E12, 5629.0], [1.79667E12, 7134.0]], "isOverall": false, "label": "Min", "isController": false}, {"data": [[1.79666994E12, 15433.5], [1.79667006E12, 7925.5], [1.79667E12, 25367.400000000005]], "isOverall": false, "label": "90th percentile", "isController": false}, {"data": [[1.79666994E12, 16681.55], [1.79667006E12, 9207.349999999999], [1.79667E12, 27889.539999999997]], "isOverall": false, "label": "99th percentile", "isController": false}, {"data": [[1.79666994E12, 9742.0], [1.79667006E12, 6783.0], [1.79667E12, 13592.0]], "isOverall": false, "label": "Median", "isController": false}, {"data": [[1.79666994E12, 15837.75], [1.79667006E12, 8067.25], [1.79667E12, 26901.1]], "isOverall": false, "label": "95th percentile", "isController": false}], "supportsControllersDiscrimination": false, "granularity": 60000, "maxX": 1.79667006E12, "title": "Response Time Percentiles Over Time (successful requests only)"}},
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
    data: {"result": {"minY": 6790.0, "minX": 1.0, "maxY": 19337.0, "series": [{"data": [[8.0, 12742.5], [2.0, 17187.0], [9.0, 13534.0], [10.0, 9178.0], [11.0, 12049.0], [3.0, 12708.0], [12.0, 10098.5], [13.0, 9250.0], [14.0, 10160.5], [15.0, 11701.5], [4.0, 19337.0], [16.0, 10367.0], [1.0, 15241.5], [17.0, 9259.0], [18.0, 7920.5], [19.0, 11105.0], [5.0, 12154.0], [6.0, 12197.5], [7.0, 11973.5], [30.0, 15973.5], [31.0, 6790.0]], "isOverall": false, "label": "Successes", "isController": false}], "supportsControllersDiscrimination": false, "granularity": 1000, "maxX": 31.0, "title": "Response Time Vs Request"}},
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
    data: {"result": {"minY": 0.0, "minX": 1.0, "maxY": 4.9E-324, "series": [{"data": [[8.0, 0.0], [2.0, 0.0], [9.0, 0.0], [10.0, 0.0], [11.0, 0.0], [3.0, 0.0], [12.0, 0.0], [13.0, 0.0], [14.0, 0.0], [15.0, 0.0], [4.0, 0.0], [16.0, 0.0], [1.0, 0.0], [17.0, 0.0], [18.0, 0.0], [19.0, 0.0], [5.0, 0.0], [6.0, 0.0], [7.0, 0.0], [30.0, 0.0], [31.0, 0.0]], "isOverall": false, "label": "Successes", "isController": false}], "supportsControllersDiscrimination": false, "granularity": 1000, "maxX": 31.0, "title": "Latencies Vs Request"}},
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
        data: {"result": {"minY": 0.23333333333333334, "minX": 1.79666994E12, "maxY": 8.4, "series": [{"data": [[1.79666994E12, 8.4], [1.79667006E12, 0.23333333333333334], [1.79667E12, 6.416666666666667]], "isOverall": false, "label": "hitsPerSecond", "isController": false}], "supportsControllersDiscrimination": false, "granularity": 60000, "maxX": 1.79667006E12, "title": "Hits Per Second"}},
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
        data: {"result": {"minY": 1.9, "minX": 1.79666994E12, "maxY": 6.733333333333333, "series": [{"data": [[1.79666994E12, 6.733333333333333], [1.79667006E12, 1.9], [1.79667E12, 6.416666666666667]], "isOverall": false, "label": "200", "isController": false}], "supportsControllersDiscrimination": false, "granularity": 60000, "maxX": 1.79667006E12, "title": "Codes Per Second"}},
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
        data: {"result": {"minY": 1.9, "minX": 1.79666994E12, "maxY": 6.733333333333333, "series": [{"data": [[1.79666994E12, 6.733333333333333], [1.79667006E12, 1.9], [1.79667E12, 6.416666666666667]], "isOverall": false, "label": "AI request completed-success", "isController": false}], "supportsControllersDiscrimination": true, "granularity": 60000, "maxX": 1.79667006E12, "title": "Transactions Per Second"}},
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
        data: {"result": {"minY": 1.9, "minX": 1.79666994E12, "maxY": 6.733333333333333, "series": [{"data": [[1.79666994E12, 6.733333333333333], [1.79667006E12, 1.9], [1.79667E12, 6.416666666666667]], "isOverall": false, "label": "Transaction-success", "isController": false}, {"data": [], "isOverall": false, "label": "Transaction-failure", "isController": false}], "supportsControllersDiscrimination": true, "granularity": 60000, "maxX": 1.79667006E12, "title": "Total Transactions Per Second"}},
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

