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
        data: {"result": {"minY": 2362.0, "minX": 0.0, "maxY": 280130.0, "series": [{"data": [[0.0, 2362.0], [0.1, 2362.0], [0.2, 2362.0], [0.3, 2362.0], [0.4, 2362.0], [0.5, 2362.0], [0.6, 2362.0], [0.7, 2362.0], [0.8, 2362.0], [0.9, 2362.0], [1.0, 2362.0], [1.1, 2560.0], [1.2, 2560.0], [1.3, 2560.0], [1.4, 2560.0], [1.5, 2560.0], [1.6, 2560.0], [1.7, 2560.0], [1.8, 2560.0], [1.9, 2560.0], [2.0, 2560.0], [2.1, 2657.0], [2.2, 2657.0], [2.3, 2657.0], [2.4, 2657.0], [2.5, 2657.0], [2.6, 2657.0], [2.7, 2657.0], [2.8, 2657.0], [2.9, 2657.0], [3.0, 2657.0], [3.1, 2748.0], [3.2, 2748.0], [3.3, 2748.0], [3.4, 2748.0], [3.5, 2748.0], [3.6, 2748.0], [3.7, 2748.0], [3.8, 2748.0], [3.9, 2748.0], [4.0, 2748.0], [4.1, 2748.0], [4.2, 2748.0], [4.3, 2748.0], [4.4, 2748.0], [4.5, 2748.0], [4.6, 2748.0], [4.7, 2748.0], [4.8, 2748.0], [4.9, 2748.0], [5.0, 2748.0], [5.1, 2748.0], [5.2, 2748.0], [5.3, 2748.0], [5.4, 2748.0], [5.5, 2748.0], [5.6, 2748.0], [5.7, 2748.0], [5.8, 2748.0], [5.9, 2748.0], [6.0, 2748.0], [6.1, 2748.0], [6.2, 2748.0], [6.3, 2748.0], [6.4, 2748.0], [6.5, 2748.0], [6.6, 2748.0], [6.7, 2748.0], [6.8, 2748.0], [6.9, 2748.0], [7.0, 2748.0], [7.1, 2748.0], [7.2, 2748.0], [7.3, 2748.0], [7.4, 2748.0], [7.5, 2748.0], [7.6, 2748.0], [7.7, 2748.0], [7.8, 2748.0], [7.9, 2748.0], [8.0, 2748.0], [8.1, 2748.0], [8.2, 2748.0], [8.3, 3045.0], [8.4, 3045.0], [8.5, 3045.0], [8.6, 3045.0], [8.7, 3045.0], [8.8, 3045.0], [8.9, 3045.0], [9.0, 3045.0], [9.1, 3045.0], [9.2, 3045.0], [9.3, 3051.0], [9.4, 3051.0], [9.5, 3051.0], [9.6, 3051.0], [9.7, 3051.0], [9.8, 3051.0], [9.9, 3051.0], [10.0, 3051.0], [10.1, 3051.0], [10.2, 3051.0], [10.3, 3051.0], [10.4, 3117.0], [10.5, 3117.0], [10.6, 3117.0], [10.7, 3117.0], [10.8, 3117.0], [10.9, 3117.0], [11.0, 3117.0], [11.1, 3117.0], [11.2, 3117.0], [11.3, 3117.0], [11.4, 3131.0], [11.5, 3131.0], [11.6, 3131.0], [11.7, 3131.0], [11.8, 3131.0], [11.9, 3131.0], [12.0, 3131.0], [12.1, 3131.0], [12.2, 3131.0], [12.3, 3131.0], [12.4, 3698.0], [12.5, 3698.0], [12.6, 3698.0], [12.7, 3698.0], [12.8, 3698.0], [12.9, 3698.0], [13.0, 3698.0], [13.1, 3698.0], [13.2, 3698.0], [13.3, 3698.0], [13.4, 3698.0], [13.5, 3701.0], [13.6, 3701.0], [13.7, 3701.0], [13.8, 3701.0], [13.9, 3701.0], [14.0, 3701.0], [14.1, 3701.0], [14.2, 3701.0], [14.3, 3701.0], [14.4, 3701.0], [14.5, 3702.0], [14.6, 3702.0], [14.7, 3702.0], [14.8, 3702.0], [14.9, 3702.0], [15.0, 3702.0], [15.1, 3702.0], [15.2, 3702.0], [15.3, 3702.0], [15.4, 3702.0], [15.5, 4056.0], [15.6, 4056.0], [15.7, 4056.0], [15.8, 4056.0], [15.9, 4056.0], [16.0, 4056.0], [16.1, 4056.0], [16.2, 4056.0], [16.3, 4056.0], [16.4, 4056.0], [16.5, 4061.0], [16.6, 4061.0], [16.7, 4061.0], [16.8, 4061.0], [16.9, 4061.0], [17.0, 4061.0], [17.1, 4061.0], [17.2, 4061.0], [17.3, 4061.0], [17.4, 4061.0], [17.5, 4061.0], [17.6, 4076.0], [17.7, 4076.0], [17.8, 4076.0], [17.9, 4076.0], [18.0, 4076.0], [18.1, 4076.0], [18.2, 4076.0], [18.3, 4076.0], [18.4, 4076.0], [18.5, 4076.0], [18.6, 4078.0], [18.7, 4078.0], [18.8, 4078.0], [18.9, 4078.0], [19.0, 4078.0], [19.1, 4078.0], [19.2, 4078.0], [19.3, 4078.0], [19.4, 4078.0], [19.5, 4078.0], [19.6, 4097.0], [19.7, 4097.0], [19.8, 4097.0], [19.9, 4097.0], [20.0, 4097.0], [20.1, 4097.0], [20.2, 4097.0], [20.3, 4097.0], [20.4, 4097.0], [20.5, 4097.0], [20.6, 4097.0], [20.7, 4106.0], [20.8, 4106.0], [20.9, 4106.0], [21.0, 4106.0], [21.1, 4106.0], [21.2, 4106.0], [21.3, 4106.0], [21.4, 4106.0], [21.5, 4106.0], [21.6, 4106.0], [21.7, 4141.0], [21.8, 4141.0], [21.9, 4141.0], [22.0, 4141.0], [22.1, 4141.0], [22.2, 4141.0], [22.3, 4141.0], [22.4, 4141.0], [22.5, 4141.0], [22.6, 4141.0], [22.7, 4403.0], [22.8, 4403.0], [22.9, 4403.0], [23.0, 4403.0], [23.1, 4403.0], [23.2, 4403.0], [23.3, 4403.0], [23.4, 4403.0], [23.5, 4403.0], [23.6, 4403.0], [23.7, 4403.0], [23.8, 29534.0], [23.9, 29534.0], [24.0, 29534.0], [24.1, 29534.0], [24.2, 29534.0], [24.3, 29534.0], [24.4, 29534.0], [24.5, 29534.0], [24.6, 29534.0], [24.7, 29534.0], [24.8, 29634.0], [24.9, 29634.0], [25.0, 29634.0], [25.1, 29634.0], [25.2, 29634.0], [25.3, 29634.0], [25.4, 29634.0], [25.5, 29634.0], [25.6, 29634.0], [25.7, 29634.0], [25.8, 29663.0], [25.9, 29663.0], [26.0, 29663.0], [26.1, 29663.0], [26.2, 29663.0], [26.3, 29663.0], [26.4, 29663.0], [26.5, 29663.0], [26.6, 29663.0], [26.7, 29663.0], [26.8, 29663.0], [26.9, 30021.0], [27.0, 30021.0], [27.1, 30021.0], [27.2, 30021.0], [27.3, 30021.0], [27.4, 30021.0], [27.5, 30021.0], [27.6, 30021.0], [27.7, 30021.0], [27.8, 30021.0], [27.9, 48342.0], [28.0, 48342.0], [28.1, 48342.0], [28.2, 48342.0], [28.3, 48342.0], [28.4, 48342.0], [28.5, 48342.0], [28.6, 48342.0], [28.7, 48342.0], [28.8, 48342.0], [28.9, 48344.0], [29.0, 48344.0], [29.1, 48344.0], [29.2, 48344.0], [29.3, 48344.0], [29.4, 48344.0], [29.5, 48344.0], [29.6, 48344.0], [29.7, 48344.0], [29.8, 48344.0], [29.9, 48457.0], [30.0, 48457.0], [30.1, 48457.0], [30.2, 48457.0], [30.3, 48457.0], [30.4, 48457.0], [30.5, 48457.0], [30.6, 48457.0], [30.7, 48457.0], [30.8, 48457.0], [30.9, 48457.0], [31.0, 48524.0], [31.1, 48524.0], [31.2, 48524.0], [31.3, 48524.0], [31.4, 48524.0], [31.5, 48524.0], [31.6, 48524.0], [31.7, 48524.0], [31.8, 48524.0], [31.9, 48524.0], [32.0, 48731.0], [32.1, 48731.0], [32.2, 48731.0], [32.3, 48731.0], [32.4, 48731.0], [32.5, 48731.0], [32.6, 48731.0], [32.7, 48731.0], [32.8, 48731.0], [32.9, 48731.0], [33.0, 49415.0], [33.1, 49415.0], [33.2, 49415.0], [33.3, 49415.0], [33.4, 49415.0], [33.5, 49415.0], [33.6, 49415.0], [33.7, 49415.0], [33.8, 49415.0], [33.9, 49415.0], [34.0, 49415.0], [34.1, 51490.0], [34.2, 51490.0], [34.3, 51490.0], [34.4, 51490.0], [34.5, 51490.0], [34.6, 51490.0], [34.7, 51490.0], [34.8, 51490.0], [34.9, 51490.0], [35.0, 51490.0], [35.1, 52713.0], [35.2, 52713.0], [35.3, 52713.0], [35.4, 52713.0], [35.5, 52713.0], [35.6, 52713.0], [35.7, 52713.0], [35.8, 52713.0], [35.9, 52713.0], [36.0, 52713.0], [36.1, 69138.0], [36.2, 69138.0], [36.3, 69138.0], [36.4, 69138.0], [36.5, 69138.0], [36.6, 69138.0], [36.7, 69138.0], [36.8, 69138.0], [36.9, 69138.0], [37.0, 69138.0], [37.1, 69138.0], [37.2, 70218.0], [37.3, 70218.0], [37.4, 70218.0], [37.5, 70218.0], [37.6, 70218.0], [37.7, 70218.0], [37.8, 70218.0], [37.9, 70218.0], [38.0, 70218.0], [38.1, 70218.0], [38.2, 70464.0], [38.3, 70464.0], [38.4, 70464.0], [38.5, 70464.0], [38.6, 70464.0], [38.7, 70464.0], [38.8, 70464.0], [38.9, 70464.0], [39.0, 70464.0], [39.1, 70464.0], [39.2, 71380.0], [39.3, 71380.0], [39.4, 71380.0], [39.5, 71380.0], [39.6, 71380.0], [39.7, 71380.0], [39.8, 71380.0], [39.9, 71380.0], [40.0, 71380.0], [40.1, 71380.0], [40.2, 71380.0], [40.3, 72005.0], [40.4, 72005.0], [40.5, 72005.0], [40.6, 72005.0], [40.7, 72005.0], [40.8, 72005.0], [40.9, 72005.0], [41.0, 72005.0], [41.1, 72005.0], [41.2, 72005.0], [41.3, 72143.0], [41.4, 72143.0], [41.5, 72143.0], [41.6, 72143.0], [41.7, 72143.0], [41.8, 72143.0], [41.9, 72143.0], [42.0, 72143.0], [42.1, 72143.0], [42.2, 72143.0], [42.3, 73066.0], [42.4, 73066.0], [42.5, 73066.0], [42.6, 73066.0], [42.7, 73066.0], [42.8, 73066.0], [42.9, 73066.0], [43.0, 73066.0], [43.1, 73066.0], [43.2, 73066.0], [43.3, 73082.0], [43.4, 73082.0], [43.5, 73082.0], [43.6, 73082.0], [43.7, 73082.0], [43.8, 73082.0], [43.9, 73082.0], [44.0, 73082.0], [44.1, 73082.0], [44.2, 73082.0], [44.3, 73082.0], [44.4, 75035.0], [44.5, 75035.0], [44.6, 75035.0], [44.7, 75035.0], [44.8, 75035.0], [44.9, 75035.0], [45.0, 75035.0], [45.1, 75035.0], [45.2, 75035.0], [45.3, 75035.0], [45.4, 76127.0], [45.5, 76127.0], [45.6, 76127.0], [45.7, 76127.0], [45.8, 76127.0], [45.9, 76127.0], [46.0, 76127.0], [46.1, 76127.0], [46.2, 76127.0], [46.3, 76127.0], [46.4, 76215.0], [46.5, 76215.0], [46.6, 76215.0], [46.7, 76215.0], [46.8, 76215.0], [46.9, 76215.0], [47.0, 76215.0], [47.1, 76215.0], [47.2, 76215.0], [47.3, 76215.0], [47.4, 76215.0], [47.5, 76318.0], [47.6, 76318.0], [47.7, 76318.0], [47.8, 76318.0], [47.9, 76318.0], [48.0, 76318.0], [48.1, 76318.0], [48.2, 76318.0], [48.3, 76318.0], [48.4, 76318.0], [48.5, 77332.0], [48.6, 77332.0], [48.7, 77332.0], [48.8, 77332.0], [48.9, 77332.0], [49.0, 77332.0], [49.1, 77332.0], [49.2, 77332.0], [49.3, 77332.0], [49.4, 77332.0], [49.5, 78039.0], [49.6, 78039.0], [49.7, 78039.0], [49.8, 78039.0], [49.9, 78039.0], [50.0, 78039.0], [50.1, 78039.0], [50.2, 78039.0], [50.3, 78039.0], [50.4, 78039.0], [50.5, 78039.0], [50.6, 78312.0], [50.7, 78312.0], [50.8, 78312.0], [50.9, 78312.0], [51.0, 78312.0], [51.1, 78312.0], [51.2, 78312.0], [51.3, 78312.0], [51.4, 78312.0], [51.5, 78312.0], [51.6, 78325.0], [51.7, 78325.0], [51.8, 78325.0], [51.9, 78325.0], [52.0, 78325.0], [52.1, 78325.0], [52.2, 78325.0], [52.3, 78325.0], [52.4, 78325.0], [52.5, 78325.0], [52.6, 78383.0], [52.7, 78383.0], [52.8, 78383.0], [52.9, 78383.0], [53.0, 78383.0], [53.1, 78383.0], [53.2, 78383.0], [53.3, 78383.0], [53.4, 78383.0], [53.5, 78383.0], [53.6, 78383.0], [53.7, 79475.0], [53.8, 79475.0], [53.9, 79475.0], [54.0, 79475.0], [54.1, 79475.0], [54.2, 79475.0], [54.3, 79475.0], [54.4, 79475.0], [54.5, 79475.0], [54.6, 79475.0], [54.7, 100787.0], [54.8, 100787.0], [54.9, 100787.0], [55.0, 100787.0], [55.1, 100787.0], [55.2, 100787.0], [55.3, 100787.0], [55.4, 100787.0], [55.5, 100787.0], [55.6, 100787.0], [55.7, 100972.0], [55.8, 100972.0], [55.9, 100972.0], [56.0, 100972.0], [56.1, 100972.0], [56.2, 100972.0], [56.3, 100972.0], [56.4, 100972.0], [56.5, 100972.0], [56.6, 100972.0], [56.7, 100972.0], [56.8, 101097.0], [56.9, 101097.0], [57.0, 101097.0], [57.1, 101097.0], [57.2, 101097.0], [57.3, 101097.0], [57.4, 101097.0], [57.5, 101097.0], [57.6, 101097.0], [57.7, 101097.0], [57.8, 101106.0], [57.9, 101106.0], [58.0, 101106.0], [58.1, 101106.0], [58.2, 101106.0], [58.3, 101106.0], [58.4, 101106.0], [58.5, 101106.0], [58.6, 101106.0], [58.7, 101106.0], [58.8, 101113.0], [58.9, 101113.0], [59.0, 101113.0], [59.1, 101113.0], [59.2, 101113.0], [59.3, 101113.0], [59.4, 101113.0], [59.5, 101113.0], [59.6, 101113.0], [59.7, 101113.0], [59.8, 119126.0], [59.9, 119126.0], [60.0, 119126.0], [60.1, 119126.0], [60.2, 119126.0], [60.3, 119126.0], [60.4, 119126.0], [60.5, 119126.0], [60.6, 119126.0], [60.7, 119126.0], [60.8, 119126.0], [60.9, 119132.0], [61.0, 119132.0], [61.1, 119132.0], [61.2, 119132.0], [61.3, 119132.0], [61.4, 119132.0], [61.5, 119132.0], [61.6, 119132.0], [61.7, 119132.0], [61.8, 119132.0], [61.9, 120915.0], [62.0, 120915.0], [62.1, 120915.0], [62.2, 120915.0], [62.3, 120915.0], [62.4, 120915.0], [62.5, 120915.0], [62.6, 120915.0], [62.7, 120915.0], [62.8, 120915.0], [62.9, 120932.0], [63.0, 120932.0], [63.1, 120932.0], [63.2, 120932.0], [63.3, 120932.0], [63.4, 120932.0], [63.5, 120932.0], [63.6, 120932.0], [63.7, 120932.0], [63.8, 120932.0], [63.9, 120932.0], [64.0, 121412.0], [64.1, 121412.0], [64.2, 121412.0], [64.3, 121412.0], [64.4, 121412.0], [64.5, 121412.0], [64.6, 121412.0], [64.7, 121412.0], [64.8, 121412.0], [64.9, 121412.0], [65.0, 121528.0], [65.1, 121528.0], [65.2, 121528.0], [65.3, 121528.0], [65.4, 121528.0], [65.5, 121528.0], [65.6, 121528.0], [65.7, 121528.0], [65.8, 121528.0], [65.9, 121528.0], [66.0, 121684.0], [66.1, 121684.0], [66.2, 121684.0], [66.3, 121684.0], [66.4, 121684.0], [66.5, 121684.0], [66.6, 121684.0], [66.7, 121684.0], [66.8, 121684.0], [66.9, 121684.0], [67.0, 121684.0], [67.1, 121717.0], [67.2, 121717.0], [67.3, 121717.0], [67.4, 121717.0], [67.5, 121717.0], [67.6, 121717.0], [67.7, 121717.0], [67.8, 121717.0], [67.9, 121717.0], [68.0, 121717.0], [68.1, 122148.0], [68.2, 122148.0], [68.3, 122148.0], [68.4, 122148.0], [68.5, 122148.0], [68.6, 122148.0], [68.7, 122148.0], [68.8, 122148.0], [68.9, 122148.0], [69.0, 122148.0], [69.1, 122231.0], [69.2, 122231.0], [69.3, 122231.0], [69.4, 122231.0], [69.5, 122231.0], [69.6, 122231.0], [69.7, 122231.0], [69.8, 122231.0], [69.9, 122231.0], [70.0, 122231.0], [70.1, 122231.0], [70.2, 167553.0], [70.3, 167553.0], [70.4, 167553.0], [70.5, 167553.0], [70.6, 167553.0], [70.7, 167553.0], [70.8, 167553.0], [70.9, 167553.0], [71.0, 167553.0], [71.1, 167553.0], [71.2, 168513.0], [71.3, 168513.0], [71.4, 168513.0], [71.5, 168513.0], [71.6, 168513.0], [71.7, 168513.0], [71.8, 168513.0], [71.9, 168513.0], [72.0, 168513.0], [72.1, 168513.0], [72.2, 169523.0], [72.3, 169523.0], [72.4, 169523.0], [72.5, 169523.0], [72.6, 169523.0], [72.7, 169523.0], [72.8, 169523.0], [72.9, 169523.0], [73.0, 169523.0], [73.1, 169523.0], [73.2, 193216.0], [73.3, 193216.0], [73.4, 193216.0], [73.5, 193216.0], [73.6, 193216.0], [73.7, 193216.0], [73.8, 193216.0], [73.9, 193216.0], [74.0, 193216.0], [74.1, 193216.0], [74.2, 193216.0], [74.3, 193512.0], [74.4, 193512.0], [74.5, 193512.0], [74.6, 193512.0], [74.7, 193512.0], [74.8, 193512.0], [74.9, 193512.0], [75.0, 193512.0], [75.1, 193512.0], [75.2, 193512.0], [75.3, 194286.0], [75.4, 194286.0], [75.5, 194286.0], [75.6, 194286.0], [75.7, 194286.0], [75.8, 194286.0], [75.9, 194286.0], [76.0, 194286.0], [76.1, 194286.0], [76.2, 194286.0], [76.3, 194570.0], [76.4, 194570.0], [76.5, 194570.0], [76.6, 194570.0], [76.7, 194570.0], [76.8, 194570.0], [76.9, 194570.0], [77.0, 194570.0], [77.1, 194570.0], [77.2, 194570.0], [77.3, 194570.0], [77.4, 204206.0], [77.5, 204206.0], [77.6, 204206.0], [77.7, 204206.0], [77.8, 204206.0], [77.9, 204206.0], [78.0, 204206.0], [78.1, 204206.0], [78.2, 204206.0], [78.3, 204206.0], [78.4, 205378.0], [78.5, 205378.0], [78.6, 205378.0], [78.7, 205378.0], [78.8, 205378.0], [78.9, 205378.0], [79.0, 205378.0], [79.1, 205378.0], [79.2, 205378.0], [79.3, 205378.0], [79.4, 205971.0], [79.5, 205971.0], [79.6, 205971.0], [79.7, 205971.0], [79.8, 205971.0], [79.9, 205971.0], [80.0, 205971.0], [80.1, 205971.0], [80.2, 205971.0], [80.3, 205971.0], [80.4, 205971.0], [80.5, 212226.0], [80.6, 212226.0], [80.7, 212226.0], [80.8, 212226.0], [80.9, 212226.0], [81.0, 212226.0], [81.1, 212226.0], [81.2, 212226.0], [81.3, 212226.0], [81.4, 212226.0], [81.5, 233973.0], [81.6, 233973.0], [81.7, 233973.0], [81.8, 233973.0], [81.9, 233973.0], [82.0, 233973.0], [82.1, 233973.0], [82.2, 233973.0], [82.3, 233973.0], [82.4, 233973.0], [82.5, 234971.0], [82.6, 234971.0], [82.7, 234971.0], [82.8, 234971.0], [82.9, 234971.0], [83.0, 234971.0], [83.1, 234971.0], [83.2, 234971.0], [83.3, 234971.0], [83.4, 234971.0], [83.5, 234971.0], [83.6, 237465.0], [83.7, 237465.0], [83.8, 237465.0], [83.9, 237465.0], [84.0, 237465.0], [84.1, 237465.0], [84.2, 237465.0], [84.3, 237465.0], [84.4, 237465.0], [84.5, 237465.0], [84.6, 239276.0], [84.7, 239276.0], [84.8, 239276.0], [84.9, 239276.0], [85.0, 239276.0], [85.1, 239276.0], [85.2, 239276.0], [85.3, 239276.0], [85.4, 239276.0], [85.5, 239276.0], [85.6, 240266.0], [85.7, 240266.0], [85.8, 240266.0], [85.9, 240266.0], [86.0, 240266.0], [86.1, 240266.0], [86.2, 240266.0], [86.3, 240266.0], [86.4, 240266.0], [86.5, 240266.0], [86.6, 240890.0], [86.7, 240890.0], [86.8, 240890.0], [86.9, 240890.0], [87.0, 240890.0], [87.1, 240890.0], [87.2, 240890.0], [87.3, 240890.0], [87.4, 240890.0], [87.5, 240890.0], [87.6, 240890.0], [87.7, 241802.0], [87.8, 241802.0], [87.9, 241802.0], [88.0, 241802.0], [88.1, 241802.0], [88.2, 241802.0], [88.3, 241802.0], [88.4, 241802.0], [88.5, 241802.0], [88.6, 241802.0], [88.7, 242956.0], [88.8, 242956.0], [88.9, 242956.0], [89.0, 242956.0], [89.1, 242956.0], [89.2, 242956.0], [89.3, 242956.0], [89.4, 242956.0], [89.5, 242956.0], [89.6, 242956.0], [89.7, 244249.0], [89.8, 244249.0], [89.9, 244249.0], [90.0, 244249.0], [90.1, 244249.0], [90.2, 244249.0], [90.3, 244249.0], [90.4, 244249.0], [90.5, 244249.0], [90.6, 244249.0], [90.7, 244249.0], [90.8, 275939.0], [90.9, 275939.0], [91.0, 275939.0], [91.1, 275939.0], [91.2, 275939.0], [91.3, 275939.0], [91.4, 275939.0], [91.5, 275939.0], [91.6, 275939.0], [91.7, 275939.0], [91.8, 276325.0], [91.9, 276325.0], [92.0, 276325.0], [92.1, 276325.0], [92.2, 276325.0], [92.3, 276325.0], [92.4, 276325.0], [92.5, 276325.0], [92.6, 276325.0], [92.7, 276325.0], [92.8, 276737.0], [92.9, 276737.0], [93.0, 276737.0], [93.1, 276737.0], [93.2, 276737.0], [93.3, 276737.0], [93.4, 276737.0], [93.5, 276737.0], [93.6, 276737.0], [93.7, 276737.0], [93.8, 276737.0], [93.9, 277631.0], [94.0, 277631.0], [94.1, 277631.0], [94.2, 277631.0], [94.3, 277631.0], [94.4, 277631.0], [94.5, 277631.0], [94.6, 277631.0], [94.7, 277631.0], [94.8, 277631.0], [94.9, 278290.0], [95.0, 278290.0], [95.1, 278290.0], [95.2, 278290.0], [95.3, 278290.0], [95.4, 278290.0], [95.5, 278290.0], [95.6, 278290.0], [95.7, 278290.0], [95.8, 278290.0], [95.9, 278548.0], [96.0, 278548.0], [96.1, 278548.0], [96.2, 278548.0], [96.3, 278548.0], [96.4, 278548.0], [96.5, 278548.0], [96.6, 278548.0], [96.7, 278548.0], [96.8, 278548.0], [96.9, 278548.0], [97.0, 279530.0], [97.1, 279530.0], [97.2, 279530.0], [97.3, 279530.0], [97.4, 279530.0], [97.5, 279530.0], [97.6, 279530.0], [97.7, 279530.0], [97.8, 279530.0], [97.9, 279530.0], [98.0, 279806.0], [98.1, 279806.0], [98.2, 279806.0], [98.3, 279806.0], [98.4, 279806.0], [98.5, 279806.0], [98.6, 279806.0], [98.7, 279806.0], [98.8, 279806.0], [98.9, 279806.0], [99.0, 280130.0], [99.1, 280130.0], [99.2, 280130.0], [99.3, 280130.0], [99.4, 280130.0], [99.5, 280130.0], [99.6, 280130.0], [99.7, 280130.0], [99.8, 280130.0], [99.9, 280130.0]], "isOverall": false, "label": "AI request completed", "isController": false}], "supportsControllersDiscrimination": true, "maxX": 100.0, "title": "Response Time Percentiles"}},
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
        data: {"result": {"minY": 1.0, "minX": 2300.0, "maxY": 5.0, "series": [{"data": [[278500.0, 1.0], [280100.0, 1.0], [193200.0, 1.0], [239200.0, 1.0], [240800.0, 1.0], [277600.0, 1.0], [276300.0, 1.0], [2300.0, 1.0], [279500.0, 1.0], [2500.0, 1.0], [2600.0, 1.0], [168500.0, 1.0], [2700.0, 5.0], [3000.0, 2.0], [194500.0, 1.0], [3100.0, 2.0], [205300.0, 1.0], [3600.0, 1.0], [3700.0, 2.0], [234900.0, 1.0], [242900.0, 1.0], [4000.0, 5.0], [4100.0, 2.0], [69100.0, 1.0], [4400.0, 1.0], [71300.0, 1.0], [72100.0, 1.0], [76100.0, 1.0], [76300.0, 1.0], [77300.0, 1.0], [78300.0, 3.0], [100700.0, 1.0], [101100.0, 2.0], [100900.0, 1.0], [119100.0, 2.0], [120900.0, 2.0], [121500.0, 1.0], [121700.0, 1.0], [122100.0, 1.0], [194200.0, 1.0], [204200.0, 1.0], [212200.0, 1.0], [237400.0, 1.0], [240200.0, 1.0], [241800.0, 1.0], [244200.0, 1.0], [29500.0, 1.0], [29600.0, 2.0], [30000.0, 1.0], [275900.0, 1.0], [276700.0, 1.0], [167500.0, 1.0], [169500.0, 1.0], [48300.0, 2.0], [48400.0, 1.0], [48500.0, 1.0], [48700.0, 1.0], [193500.0, 1.0], [49400.0, 1.0], [51400.0, 1.0], [52700.0, 1.0], [205900.0, 1.0], [233900.0, 1.0], [278200.0, 1.0], [70200.0, 1.0], [70400.0, 1.0], [72000.0, 1.0], [73000.0, 2.0], [279800.0, 1.0], [75000.0, 1.0], [76200.0, 1.0], [78000.0, 1.0], [79400.0, 1.0], [101000.0, 1.0], [121400.0, 1.0], [121600.0, 1.0], [122200.0, 1.0]], "isOverall": false, "label": "AI request completed", "isController": false}], "supportsControllersDiscrimination": true, "granularity": 100, "maxX": 280100.0, "title": "Response Time Distribution"}},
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
        data: {"result": {"minY": 97.0, "minX": 2.0, "ticks": [[0, "Requests having \nresponse time <= 500ms"], [1, "Requests having \nresponse time > 500ms and <= 1,500ms"], [2, "Requests having \nresponse time > 1,500ms"], [3, "Requests in error"]], "maxY": 97.0, "series": [{"data": [], "color": "#9ACD32", "isOverall": false, "label": "Requests having \nresponse time <= 500ms", "isController": false}, {"data": [], "color": "yellow", "isOverall": false, "label": "Requests having \nresponse time > 500ms and <= 1,500ms", "isController": false}, {"data": [[2.0, 97.0]], "color": "orange", "isOverall": false, "label": "Requests having \nresponse time > 1,500ms", "isController": false}, {"data": [], "color": "#FF6347", "isOverall": false, "label": "Requests in error", "isController": false}], "supportsControllersDiscrimination": false, "maxX": 2.0, "title": "Synthetic Response Times Distribution"}},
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
        data: {"result": {"minY": 54.95652173913044, "minX": 1.79602542E12, "maxY": 100.0, "series": [{"data": [[1.79602572E12, 100.0], [1.79602542E12, 54.95652173913044], [1.79602554E12, 100.0], [1.79602548E12, 100.0], [1.79602566E12, 100.0], [1.7960256E12, 100.0]], "isOverall": false, "label": "Guests", "isController": false}], "supportsControllersDiscrimination": false, "granularity": 60000, "maxX": 1.79602572E12, "title": "Active Threads Over Time"}},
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
        data: {"result": {"minY": 2664.875, "minX": 38.0, "maxY": 139777.8783783784, "series": [{"data": [[66.0, 3051.0], [69.0, 3607.0], [38.0, 2664.875], [79.0, 4106.0], [80.0, 4141.0], [84.0, 4061.0], [85.0, 4078.0], [48.0, 3558.0], [100.0, 139777.8783783784], [57.0, 3045.0], [58.0, 4239.5], [63.0, 4056.0]], "isOverall": false, "label": "AI request completed", "isController": false}, {"data": [[89.31958762886596, 107436.54639175256]], "isOverall": false, "label": "AI request completed-Aggregated", "isController": false}], "supportsControllersDiscrimination": true, "maxX": 100.0, "title": "Time VS Threads"}},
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
        data : {"result": {"minY": 0.0, "minX": 1.79602542E12, "maxY": 4.9E-324, "series": [{"data": [[1.79602572E12, 0.0], [1.79602542E12, 0.0], [1.79602554E12, 0.0], [1.79602548E12, 0.0], [1.79602566E12, 0.0], [1.7960256E12, 0.0]], "isOverall": false, "label": "Bytes received per second", "isController": false}, {"data": [[1.79602572E12, 0.0], [1.79602542E12, 0.0], [1.79602554E12, 0.0], [1.79602548E12, 0.0], [1.79602566E12, 0.0], [1.7960256E12, 0.0]], "isOverall": false, "label": "Bytes sent per second", "isController": false}], "supportsControllersDiscrimination": false, "granularity": 60000, "maxX": 1.79602572E12, "title": "Bytes Throughput Over Time"}},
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
        data: {"result": {"minY": 3381.8260869565215, "minX": 1.79602542E12, "maxY": 270890.7, "series": [{"data": [[1.79602572E12, 270890.7], [1.79602542E12, 3381.8260869565215], [1.79602554E12, 95853.6896551724], [1.79602548E12, 49754.25], [1.79602566E12, 224001.73333333334], [1.7960256E12, 174701.25]], "isOverall": false, "label": "AI request completed", "isController": false}], "supportsControllersDiscrimination": true, "granularity": 60000, "maxX": 1.79602572E12, "title": "Response Time Over Time"}},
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
        data: {"result": {"minY": 0.0, "minX": 1.79602542E12, "maxY": 4.9E-324, "series": [{"data": [[1.79602572E12, 0.0], [1.79602542E12, 0.0], [1.79602554E12, 0.0], [1.79602548E12, 0.0], [1.79602566E12, 0.0], [1.7960256E12, 0.0]], "isOverall": false, "label": "AI request completed", "isController": false}], "supportsControllersDiscrimination": true, "granularity": 60000, "maxX": 1.79602572E12, "title": "Latencies Over Time"}},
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
        data: {"result": {"minY": 0.0, "minX": 1.79602542E12, "maxY": 4.9E-324, "series": [{"data": [[1.79602572E12, 0.0], [1.79602542E12, 0.0], [1.79602554E12, 0.0], [1.79602548E12, 0.0], [1.79602566E12, 0.0], [1.7960256E12, 0.0]], "isOverall": false, "label": "AI request completed", "isController": false}], "supportsControllersDiscrimination": true, "granularity": 60000, "maxX": 1.79602572E12, "title": "Connect Time Over Time"}},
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
        data: {"result": {"minY": 2362.0, "minX": 1.79602542E12, "maxY": 280130.0, "series": [{"data": [[1.79602572E12, 280130.0], [1.79602542E12, 4403.0], [1.79602554E12, 122231.0], [1.79602548E12, 71380.0], [1.79602566E12, 244249.0], [1.7960256E12, 193216.0]], "isOverall": false, "label": "Max", "isController": false}, {"data": [[1.79602572E12, 205971.0], [1.79602542E12, 2362.0], [1.79602554E12, 72005.0], [1.79602548E12, 29534.0], [1.79602566E12, 193512.0], [1.7960256E12, 167553.0]], "isOverall": false, "label": "Min", "isController": false}, {"data": [[1.79602572E12, 280097.6], [1.79602542E12, 4127.0], [1.79602554E12, 121717.0], [1.79602548E12, 70738.8], [1.79602566E12, 243473.2], [1.7960256E12, 193216.0]], "isOverall": false, "label": "90th percentile", "isController": false}, {"data": [[1.79602572E12, 280130.0], [1.79602542E12, 4403.0], [1.79602554E12, 122231.0], [1.79602548E12, 71380.0], [1.79602566E12, 244249.0], [1.7960256E12, 193216.0]], "isOverall": false, "label": "99th percentile", "isController": false}, {"data": [[1.79602572E12, 277960.5], [1.79602542E12, 3131.0], [1.79602554E12, 100787.0], [1.79602548E12, 48627.5], [1.79602566E12, 234971.0], [1.7960256E12, 169018.0]], "isOverall": false, "label": "Median", "isController": false}, {"data": [[1.79602572E12, 280130.0], [1.79602542E12, 4350.599999999999], [1.79602554E12, 122189.5], [1.79602548E12, 71380.0], [1.79602566E12, 244249.0], [1.7960256E12, 193216.0]], "isOverall": false, "label": "95th percentile", "isController": false}], "supportsControllersDiscrimination": false, "granularity": 60000, "maxX": 1.79602572E12, "title": "Response Time Percentiles Over Time (successful requests only)"}},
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
    data: {"result": {"minY": 2748.0, "minX": 1.0, "maxY": 169523.0, "series": [{"data": [[8.0, 2748.0], [4.0, 4123.5], [1.0, 169523.0], [2.0, 120640.0], [3.0, 75289.0]], "isOverall": false, "label": "Successes", "isController": false}], "supportsControllersDiscrimination": false, "granularity": 1000, "maxX": 8.0, "title": "Response Time Vs Request"}},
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
    data: {"result": {"minY": 0.0, "minX": 1.0, "maxY": 4.9E-324, "series": [{"data": [[8.0, 0.0], [4.0, 0.0], [1.0, 0.0], [2.0, 0.0], [3.0, 0.0]], "isOverall": false, "label": "Successes", "isController": false}], "supportsControllersDiscrimination": false, "granularity": 1000, "maxX": 8.0, "title": "Latencies Vs Request"}},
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
        data: {"result": {"minY": 0.05, "minX": 1.79602542E12, "maxY": 1.5666666666666667, "series": [{"data": [[1.79602542E12, 1.5666666666666667], [1.79602548E12, 0.05]], "isOverall": false, "label": "hitsPerSecond", "isController": false}], "supportsControllersDiscrimination": false, "granularity": 60000, "maxX": 1.79602548E12, "title": "Hits Per Second"}},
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
        data: {"result": {"minY": 0.06666666666666667, "minX": 1.79602542E12, "maxY": 0.48333333333333334, "series": [{"data": [[1.79602572E12, 0.16666666666666666], [1.79602542E12, 0.38333333333333336], [1.79602554E12, 0.48333333333333334], [1.79602548E12, 0.26666666666666666], [1.79602566E12, 0.25], [1.7960256E12, 0.06666666666666667]], "isOverall": false, "label": "200", "isController": false}], "supportsControllersDiscrimination": false, "granularity": 60000, "maxX": 1.79602572E12, "title": "Codes Per Second"}},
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
        data: {"result": {"minY": 0.06666666666666667, "minX": 1.79602542E12, "maxY": 0.48333333333333334, "series": [{"data": [[1.79602572E12, 0.16666666666666666], [1.79602542E12, 0.38333333333333336], [1.79602554E12, 0.48333333333333334], [1.79602548E12, 0.26666666666666666], [1.79602566E12, 0.25], [1.7960256E12, 0.06666666666666667]], "isOverall": false, "label": "AI request completed-success", "isController": false}], "supportsControllersDiscrimination": true, "granularity": 60000, "maxX": 1.79602572E12, "title": "Transactions Per Second"}},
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
        data: {"result": {"minY": 0.06666666666666667, "minX": 1.79602542E12, "maxY": 0.48333333333333334, "series": [{"data": [[1.79602572E12, 0.16666666666666666], [1.79602542E12, 0.38333333333333336], [1.79602554E12, 0.48333333333333334], [1.79602548E12, 0.26666666666666666], [1.79602566E12, 0.25], [1.7960256E12, 0.06666666666666667]], "isOverall": false, "label": "Transaction-success", "isController": false}, {"data": [], "isOverall": false, "label": "Transaction-failure", "isController": false}], "supportsControllersDiscrimination": true, "granularity": 60000, "maxX": 1.79602572E12, "title": "Total Transactions Per Second"}},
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

