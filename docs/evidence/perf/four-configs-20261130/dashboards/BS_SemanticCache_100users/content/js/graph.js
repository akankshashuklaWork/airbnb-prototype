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
        data: {"result": {"minY": 1726.0, "minX": 0.0, "maxY": 279264.0, "series": [{"data": [[0.0, 1726.0], [0.1, 1726.0], [0.2, 1726.0], [0.3, 1726.0], [0.4, 1726.0], [0.5, 1726.0], [0.6, 1726.0], [0.7, 1726.0], [0.8, 1726.0], [0.9, 1726.0], [1.0, 1726.0], [1.1, 1726.0], [1.2, 25715.0], [1.3, 25715.0], [1.4, 25715.0], [1.5, 25715.0], [1.6, 25715.0], [1.7, 25715.0], [1.8, 25715.0], [1.9, 25715.0], [2.0, 25715.0], [2.1, 25715.0], [2.2, 25715.0], [2.3, 26030.0], [2.4, 26030.0], [2.5, 26030.0], [2.6, 26030.0], [2.7, 26030.0], [2.8, 26030.0], [2.9, 26030.0], [3.0, 26030.0], [3.1, 26030.0], [3.2, 26030.0], [3.3, 26030.0], [3.4, 26044.0], [3.5, 26044.0], [3.6, 26044.0], [3.7, 26044.0], [3.8, 26044.0], [3.9, 26044.0], [4.0, 26044.0], [4.1, 26044.0], [4.2, 26044.0], [4.3, 26044.0], [4.4, 26044.0], [4.5, 27075.0], [4.6, 27075.0], [4.7, 27075.0], [4.8, 27075.0], [4.9, 27075.0], [5.0, 27075.0], [5.1, 27075.0], [5.2, 27075.0], [5.3, 27075.0], [5.4, 27075.0], [5.5, 27075.0], [5.6, 27083.0], [5.7, 27083.0], [5.8, 27083.0], [5.9, 27083.0], [6.0, 27083.0], [6.1, 27083.0], [6.2, 27083.0], [6.3, 27083.0], [6.4, 27083.0], [6.5, 27083.0], [6.6, 27083.0], [6.7, 27084.0], [6.8, 27084.0], [6.9, 27084.0], [7.0, 27084.0], [7.1, 27084.0], [7.2, 27084.0], [7.3, 27084.0], [7.4, 27084.0], [7.5, 27084.0], [7.6, 27084.0], [7.7, 27084.0], [7.8, 27086.0], [7.9, 27086.0], [8.0, 27086.0], [8.1, 27086.0], [8.2, 27086.0], [8.3, 27086.0], [8.4, 27086.0], [8.5, 27086.0], [8.6, 27086.0], [8.7, 27086.0], [8.8, 27086.0], [8.9, 27095.0], [9.0, 27095.0], [9.1, 27095.0], [9.2, 27095.0], [9.3, 27095.0], [9.4, 27095.0], [9.5, 27095.0], [9.6, 27095.0], [9.7, 27095.0], [9.8, 27095.0], [9.9, 27095.0], [10.0, 27098.0], [10.1, 27098.0], [10.2, 27098.0], [10.3, 27098.0], [10.4, 27098.0], [10.5, 27098.0], [10.6, 27098.0], [10.7, 27098.0], [10.8, 27098.0], [10.9, 27098.0], [11.0, 27098.0], [11.1, 27098.0], [11.2, 46625.0], [11.3, 46625.0], [11.4, 46625.0], [11.5, 46625.0], [11.6, 46625.0], [11.7, 46625.0], [11.8, 46625.0], [11.9, 46625.0], [12.0, 46625.0], [12.1, 46625.0], [12.2, 46625.0], [12.3, 56639.0], [12.4, 56639.0], [12.5, 56639.0], [12.6, 56639.0], [12.7, 56639.0], [12.8, 56639.0], [12.9, 56639.0], [13.0, 56639.0], [13.1, 56639.0], [13.2, 56639.0], [13.3, 56639.0], [13.4, 58031.0], [13.5, 58031.0], [13.6, 58031.0], [13.7, 58031.0], [13.8, 58031.0], [13.9, 58031.0], [14.0, 58031.0], [14.1, 58031.0], [14.2, 58031.0], [14.3, 58031.0], [14.4, 58031.0], [14.5, 58061.0], [14.6, 58061.0], [14.7, 58061.0], [14.8, 58061.0], [14.9, 58061.0], [15.0, 58061.0], [15.1, 58061.0], [15.2, 58061.0], [15.3, 58061.0], [15.4, 58061.0], [15.5, 58061.0], [15.6, 58234.0], [15.7, 58234.0], [15.8, 58234.0], [15.9, 58234.0], [16.0, 58234.0], [16.1, 58234.0], [16.2, 58234.0], [16.3, 58234.0], [16.4, 58234.0], [16.5, 58234.0], [16.6, 58234.0], [16.7, 58287.0], [16.8, 58287.0], [16.9, 58287.0], [17.0, 58287.0], [17.1, 58287.0], [17.2, 58287.0], [17.3, 58287.0], [17.4, 58287.0], [17.5, 58287.0], [17.6, 58287.0], [17.7, 58287.0], [17.8, 58307.0], [17.9, 58307.0], [18.0, 58307.0], [18.1, 58307.0], [18.2, 58307.0], [18.3, 58307.0], [18.4, 58307.0], [18.5, 58307.0], [18.6, 58307.0], [18.7, 58307.0], [18.8, 58307.0], [18.9, 58405.0], [19.0, 58405.0], [19.1, 58405.0], [19.2, 58405.0], [19.3, 58405.0], [19.4, 58405.0], [19.5, 58405.0], [19.6, 58405.0], [19.7, 58405.0], [19.8, 58405.0], [19.9, 58405.0], [20.0, 77313.0], [20.1, 77313.0], [20.2, 77313.0], [20.3, 77313.0], [20.4, 77313.0], [20.5, 77313.0], [20.6, 77313.0], [20.7, 77313.0], [20.8, 77313.0], [20.9, 77313.0], [21.0, 77313.0], [21.1, 77313.0], [21.2, 96820.0], [21.3, 96820.0], [21.4, 96820.0], [21.5, 96820.0], [21.6, 96820.0], [21.7, 96820.0], [21.8, 96820.0], [21.9, 96820.0], [22.0, 96820.0], [22.1, 96820.0], [22.2, 96820.0], [22.3, 96945.0], [22.4, 96945.0], [22.5, 96945.0], [22.6, 96945.0], [22.7, 96945.0], [22.8, 96945.0], [22.9, 96945.0], [23.0, 96945.0], [23.1, 96945.0], [23.2, 96945.0], [23.3, 96945.0], [23.4, 97045.0], [23.5, 97045.0], [23.6, 97045.0], [23.7, 97045.0], [23.8, 97045.0], [23.9, 97045.0], [24.0, 97045.0], [24.1, 97045.0], [24.2, 97045.0], [24.3, 97045.0], [24.4, 97045.0], [24.5, 97142.0], [24.6, 97142.0], [24.7, 97142.0], [24.8, 97142.0], [24.9, 97142.0], [25.0, 97142.0], [25.1, 97142.0], [25.2, 97142.0], [25.3, 97142.0], [25.4, 97142.0], [25.5, 97142.0], [25.6, 97476.0], [25.7, 97476.0], [25.8, 97476.0], [25.9, 97476.0], [26.0, 97476.0], [26.1, 97476.0], [26.2, 97476.0], [26.3, 97476.0], [26.4, 97476.0], [26.5, 97476.0], [26.6, 97476.0], [26.7, 97899.0], [26.8, 97899.0], [26.9, 97899.0], [27.0, 97899.0], [27.1, 97899.0], [27.2, 97899.0], [27.3, 97899.0], [27.4, 97899.0], [27.5, 97899.0], [27.6, 97899.0], [27.7, 97899.0], [27.8, 97937.0], [27.9, 97937.0], [28.0, 97937.0], [28.1, 97937.0], [28.2, 97937.0], [28.3, 97937.0], [28.4, 97937.0], [28.5, 97937.0], [28.6, 97937.0], [28.7, 97937.0], [28.8, 97937.0], [28.9, 98070.0], [29.0, 98070.0], [29.1, 98070.0], [29.2, 98070.0], [29.3, 98070.0], [29.4, 98070.0], [29.5, 98070.0], [29.6, 98070.0], [29.7, 98070.0], [29.8, 98070.0], [29.9, 98070.0], [30.0, 98221.0], [30.1, 98221.0], [30.2, 98221.0], [30.3, 98221.0], [30.4, 98221.0], [30.5, 98221.0], [30.6, 98221.0], [30.7, 98221.0], [30.8, 98221.0], [30.9, 98221.0], [31.0, 98221.0], [31.1, 98221.0], [31.2, 98334.0], [31.3, 98334.0], [31.4, 98334.0], [31.5, 98334.0], [31.6, 98334.0], [31.7, 98334.0], [31.8, 98334.0], [31.9, 98334.0], [32.0, 98334.0], [32.1, 98334.0], [32.2, 98334.0], [32.3, 116443.0], [32.4, 116443.0], [32.5, 116443.0], [32.6, 116443.0], [32.7, 116443.0], [32.8, 116443.0], [32.9, 116443.0], [33.0, 116443.0], [33.1, 116443.0], [33.2, 116443.0], [33.3, 116443.0], [33.4, 116491.0], [33.5, 116491.0], [33.6, 116491.0], [33.7, 116491.0], [33.8, 116491.0], [33.9, 116491.0], [34.0, 116491.0], [34.1, 116491.0], [34.2, 116491.0], [34.3, 116491.0], [34.4, 116491.0], [34.5, 117124.0], [34.6, 117124.0], [34.7, 117124.0], [34.8, 117124.0], [34.9, 117124.0], [35.0, 117124.0], [35.1, 117124.0], [35.2, 117124.0], [35.3, 117124.0], [35.4, 117124.0], [35.5, 117124.0], [35.6, 117217.0], [35.7, 117217.0], [35.8, 117217.0], [35.9, 117217.0], [36.0, 117217.0], [36.1, 117217.0], [36.2, 117217.0], [36.3, 117217.0], [36.4, 117217.0], [36.5, 117217.0], [36.6, 117217.0], [36.7, 117229.0], [36.8, 117229.0], [36.9, 117229.0], [37.0, 117229.0], [37.1, 117229.0], [37.2, 117229.0], [37.3, 117229.0], [37.4, 117229.0], [37.5, 117229.0], [37.6, 117229.0], [37.7, 117229.0], [37.8, 117325.0], [37.9, 117325.0], [38.0, 117325.0], [38.1, 117325.0], [38.2, 117325.0], [38.3, 117325.0], [38.4, 117325.0], [38.5, 117325.0], [38.6, 117325.0], [38.7, 117325.0], [38.8, 117325.0], [38.9, 117683.0], [39.0, 117683.0], [39.1, 117683.0], [39.2, 117683.0], [39.3, 117683.0], [39.4, 117683.0], [39.5, 117683.0], [39.6, 117683.0], [39.7, 117683.0], [39.8, 117683.0], [39.9, 117683.0], [40.0, 117683.0], [40.1, 118054.0], [40.2, 118054.0], [40.3, 118054.0], [40.4, 118054.0], [40.5, 118054.0], [40.6, 118054.0], [40.7, 118054.0], [40.8, 118054.0], [40.9, 118054.0], [41.0, 118054.0], [41.1, 118054.0], [41.2, 118136.0], [41.3, 118136.0], [41.4, 118136.0], [41.5, 118136.0], [41.6, 118136.0], [41.7, 118136.0], [41.8, 118136.0], [41.9, 118136.0], [42.0, 118136.0], [42.1, 118136.0], [42.2, 118136.0], [42.3, 118230.0], [42.4, 118230.0], [42.5, 118230.0], [42.6, 118230.0], [42.7, 118230.0], [42.8, 118230.0], [42.9, 118230.0], [43.0, 118230.0], [43.1, 118230.0], [43.2, 118230.0], [43.3, 118230.0], [43.4, 118340.0], [43.5, 118340.0], [43.6, 118340.0], [43.7, 118340.0], [43.8, 118340.0], [43.9, 118340.0], [44.0, 118340.0], [44.1, 118340.0], [44.2, 118340.0], [44.3, 118340.0], [44.4, 118340.0], [44.5, 118353.0], [44.6, 118353.0], [44.7, 118353.0], [44.8, 118353.0], [44.9, 118353.0], [45.0, 118353.0], [45.1, 118353.0], [45.2, 118353.0], [45.3, 118353.0], [45.4, 118353.0], [45.5, 118353.0], [45.6, 118361.0], [45.7, 118361.0], [45.8, 118361.0], [45.9, 118361.0], [46.0, 118361.0], [46.1, 118361.0], [46.2, 118361.0], [46.3, 118361.0], [46.4, 118361.0], [46.5, 118361.0], [46.6, 118361.0], [46.7, 136866.0], [46.8, 136866.0], [46.9, 136866.0], [47.0, 136866.0], [47.1, 136866.0], [47.2, 136866.0], [47.3, 136866.0], [47.4, 136866.0], [47.5, 136866.0], [47.6, 136866.0], [47.7, 136866.0], [47.8, 193673.0], [47.9, 193673.0], [48.0, 193673.0], [48.1, 193673.0], [48.2, 193673.0], [48.3, 193673.0], [48.4, 193673.0], [48.5, 193673.0], [48.6, 193673.0], [48.7, 193673.0], [48.8, 193673.0], [48.9, 194690.0], [49.0, 194690.0], [49.1, 194690.0], [49.2, 194690.0], [49.3, 194690.0], [49.4, 194690.0], [49.5, 194690.0], [49.6, 194690.0], [49.7, 194690.0], [49.8, 194690.0], [49.9, 194690.0], [50.0, 194690.0], [50.1, 194710.0], [50.2, 194710.0], [50.3, 194710.0], [50.4, 194710.0], [50.5, 194710.0], [50.6, 194710.0], [50.7, 194710.0], [50.8, 194710.0], [50.9, 194710.0], [51.0, 194710.0], [51.1, 194710.0], [51.2, 194840.0], [51.3, 194840.0], [51.4, 194840.0], [51.5, 194840.0], [51.6, 194840.0], [51.7, 194840.0], [51.8, 194840.0], [51.9, 194840.0], [52.0, 194840.0], [52.1, 194840.0], [52.2, 194840.0], [52.3, 195225.0], [52.4, 195225.0], [52.5, 195225.0], [52.6, 195225.0], [52.7, 195225.0], [52.8, 195225.0], [52.9, 195225.0], [53.0, 195225.0], [53.1, 195225.0], [53.2, 195225.0], [53.3, 195225.0], [53.4, 195873.0], [53.5, 195873.0], [53.6, 195873.0], [53.7, 195873.0], [53.8, 195873.0], [53.9, 195873.0], [54.0, 195873.0], [54.1, 195873.0], [54.2, 195873.0], [54.3, 195873.0], [54.4, 195873.0], [54.5, 195927.0], [54.6, 195927.0], [54.7, 195927.0], [54.8, 195927.0], [54.9, 195927.0], [55.0, 195927.0], [55.1, 195927.0], [55.2, 195927.0], [55.3, 195927.0], [55.4, 195927.0], [55.5, 195927.0], [55.6, 196093.0], [55.7, 196093.0], [55.8, 196093.0], [55.9, 196093.0], [56.0, 196093.0], [56.1, 196093.0], [56.2, 196093.0], [56.3, 196093.0], [56.4, 196093.0], [56.5, 196093.0], [56.6, 196093.0], [56.7, 196112.0], [56.8, 196112.0], [56.9, 196112.0], [57.0, 196112.0], [57.1, 196112.0], [57.2, 196112.0], [57.3, 196112.0], [57.4, 196112.0], [57.5, 196112.0], [57.6, 196112.0], [57.7, 196112.0], [57.8, 196142.0], [57.9, 196142.0], [58.0, 196142.0], [58.1, 196142.0], [58.2, 196142.0], [58.3, 196142.0], [58.4, 196142.0], [58.5, 196142.0], [58.6, 196142.0], [58.7, 196142.0], [58.8, 196142.0], [58.9, 215058.0], [59.0, 215058.0], [59.1, 215058.0], [59.2, 215058.0], [59.3, 215058.0], [59.4, 215058.0], [59.5, 215058.0], [59.6, 215058.0], [59.7, 215058.0], [59.8, 215058.0], [59.9, 215058.0], [60.0, 215058.0], [60.1, 215228.0], [60.2, 215228.0], [60.3, 215228.0], [60.4, 215228.0], [60.5, 215228.0], [60.6, 215228.0], [60.7, 215228.0], [60.8, 215228.0], [60.9, 215228.0], [61.0, 215228.0], [61.1, 215228.0], [61.2, 215263.0], [61.3, 215263.0], [61.4, 215263.0], [61.5, 215263.0], [61.6, 215263.0], [61.7, 215263.0], [61.8, 215263.0], [61.9, 215263.0], [62.0, 215263.0], [62.1, 215263.0], [62.2, 215263.0], [62.3, 216013.0], [62.4, 216013.0], [62.5, 216013.0], [62.6, 216013.0], [62.7, 216013.0], [62.8, 216013.0], [62.9, 216013.0], [63.0, 216013.0], [63.1, 216013.0], [63.2, 216013.0], [63.3, 216013.0], [63.4, 216066.0], [63.5, 216066.0], [63.6, 216066.0], [63.7, 216066.0], [63.8, 216066.0], [63.9, 216066.0], [64.0, 216066.0], [64.1, 216066.0], [64.2, 216066.0], [64.3, 216066.0], [64.4, 216066.0], [64.5, 216127.0], [64.6, 216127.0], [64.7, 216127.0], [64.8, 216127.0], [64.9, 216127.0], [65.0, 216127.0], [65.1, 216127.0], [65.2, 216127.0], [65.3, 216127.0], [65.4, 216127.0], [65.5, 216127.0], [65.6, 216236.0], [65.7, 216236.0], [65.8, 216236.0], [65.9, 216236.0], [66.0, 216236.0], [66.1, 216236.0], [66.2, 216236.0], [66.3, 216236.0], [66.4, 216236.0], [66.5, 216236.0], [66.6, 216236.0], [66.7, 216276.0], [66.8, 216276.0], [66.9, 216276.0], [67.0, 216276.0], [67.1, 216276.0], [67.2, 216276.0], [67.3, 216276.0], [67.4, 216276.0], [67.5, 216276.0], [67.6, 216276.0], [67.7, 216276.0], [67.8, 216333.0], [67.9, 216333.0], [68.0, 216333.0], [68.1, 216333.0], [68.2, 216333.0], [68.3, 216333.0], [68.4, 216333.0], [68.5, 216333.0], [68.6, 216333.0], [68.7, 216333.0], [68.8, 216333.0], [68.9, 216487.0], [69.0, 216487.0], [69.1, 216487.0], [69.2, 216487.0], [69.3, 216487.0], [69.4, 216487.0], [69.5, 216487.0], [69.6, 216487.0], [69.7, 216487.0], [69.8, 216487.0], [69.9, 216487.0], [70.0, 216487.0], [70.1, 216578.0], [70.2, 216578.0], [70.3, 216578.0], [70.4, 216578.0], [70.5, 216578.0], [70.6, 216578.0], [70.7, 216578.0], [70.8, 216578.0], [70.9, 216578.0], [71.0, 216578.0], [71.1, 216578.0], [71.2, 216680.0], [71.3, 216680.0], [71.4, 216680.0], [71.5, 216680.0], [71.6, 216680.0], [71.7, 216680.0], [71.8, 216680.0], [71.9, 216680.0], [72.0, 216680.0], [72.1, 216680.0], [72.2, 216680.0], [72.3, 216780.0], [72.4, 216780.0], [72.5, 216780.0], [72.6, 216780.0], [72.7, 216780.0], [72.8, 216780.0], [72.9, 216780.0], [73.0, 216780.0], [73.1, 216780.0], [73.2, 216780.0], [73.3, 216780.0], [73.4, 235752.0], [73.5, 235752.0], [73.6, 235752.0], [73.7, 235752.0], [73.8, 235752.0], [73.9, 235752.0], [74.0, 235752.0], [74.1, 235752.0], [74.2, 235752.0], [74.3, 235752.0], [74.4, 235752.0], [74.5, 254090.0], [74.6, 254090.0], [74.7, 254090.0], [74.8, 254090.0], [74.9, 254090.0], [75.0, 254090.0], [75.1, 254090.0], [75.2, 254090.0], [75.3, 254090.0], [75.4, 254090.0], [75.5, 254090.0], [75.6, 254560.0], [75.7, 254560.0], [75.8, 254560.0], [75.9, 254560.0], [76.0, 254560.0], [76.1, 254560.0], [76.2, 254560.0], [76.3, 254560.0], [76.4, 254560.0], [76.5, 254560.0], [76.6, 254560.0], [76.7, 254637.0], [76.8, 254637.0], [76.9, 254637.0], [77.0, 254637.0], [77.1, 254637.0], [77.2, 254637.0], [77.3, 254637.0], [77.4, 254637.0], [77.5, 254637.0], [77.6, 254637.0], [77.7, 254637.0], [77.8, 254697.0], [77.9, 254697.0], [78.0, 254697.0], [78.1, 254697.0], [78.2, 254697.0], [78.3, 254697.0], [78.4, 254697.0], [78.5, 254697.0], [78.6, 254697.0], [78.7, 254697.0], [78.8, 254697.0], [78.9, 254786.0], [79.0, 254786.0], [79.1, 254786.0], [79.2, 254786.0], [79.3, 254786.0], [79.4, 254786.0], [79.5, 254786.0], [79.6, 254786.0], [79.7, 254786.0], [79.8, 254786.0], [79.9, 254786.0], [80.0, 254786.0], [80.1, 254962.0], [80.2, 254962.0], [80.3, 254962.0], [80.4, 254962.0], [80.5, 254962.0], [80.6, 254962.0], [80.7, 254962.0], [80.8, 254962.0], [80.9, 254962.0], [81.0, 254962.0], [81.1, 254962.0], [81.2, 255163.0], [81.3, 255163.0], [81.4, 255163.0], [81.5, 255163.0], [81.6, 255163.0], [81.7, 255163.0], [81.8, 255163.0], [81.9, 255163.0], [82.0, 255163.0], [82.1, 255163.0], [82.2, 255163.0], [82.3, 255358.0], [82.4, 255358.0], [82.5, 255358.0], [82.6, 255358.0], [82.7, 255358.0], [82.8, 255358.0], [82.9, 255358.0], [83.0, 255358.0], [83.1, 255358.0], [83.2, 255358.0], [83.3, 255358.0], [83.4, 255596.0], [83.5, 255596.0], [83.6, 255596.0], [83.7, 255596.0], [83.8, 255596.0], [83.9, 255596.0], [84.0, 255596.0], [84.1, 255596.0], [84.2, 255596.0], [84.3, 255596.0], [84.4, 255596.0], [84.5, 255612.0], [84.6, 255612.0], [84.7, 255612.0], [84.8, 255612.0], [84.9, 255612.0], [85.0, 255612.0], [85.1, 255612.0], [85.2, 255612.0], [85.3, 255612.0], [85.4, 255612.0], [85.5, 255612.0], [85.6, 276944.0], [85.7, 276944.0], [85.8, 276944.0], [85.9, 276944.0], [86.0, 276944.0], [86.1, 276944.0], [86.2, 276944.0], [86.3, 276944.0], [86.4, 276944.0], [86.5, 276944.0], [86.6, 276944.0], [86.7, 277308.0], [86.8, 277308.0], [86.9, 277308.0], [87.0, 277308.0], [87.1, 277308.0], [87.2, 277308.0], [87.3, 277308.0], [87.4, 277308.0], [87.5, 277308.0], [87.6, 277308.0], [87.7, 277308.0], [87.8, 277341.0], [87.9, 277341.0], [88.0, 277341.0], [88.1, 277341.0], [88.2, 277341.0], [88.3, 277341.0], [88.4, 277341.0], [88.5, 277341.0], [88.6, 277341.0], [88.7, 277341.0], [88.8, 277341.0], [88.9, 277524.0], [89.0, 277524.0], [89.1, 277524.0], [89.2, 277524.0], [89.3, 277524.0], [89.4, 277524.0], [89.5, 277524.0], [89.6, 277524.0], [89.7, 277524.0], [89.8, 277524.0], [89.9, 277524.0], [90.0, 277524.0], [90.1, 277760.0], [90.2, 277760.0], [90.3, 277760.0], [90.4, 277760.0], [90.5, 277760.0], [90.6, 277760.0], [90.7, 277760.0], [90.8, 277760.0], [90.9, 277760.0], [91.0, 277760.0], [91.1, 277760.0], [91.2, 278017.0], [91.3, 278017.0], [91.4, 278017.0], [91.5, 278017.0], [91.6, 278017.0], [91.7, 278017.0], [91.8, 278017.0], [91.9, 278017.0], [92.0, 278017.0], [92.1, 278017.0], [92.2, 278017.0], [92.3, 278139.0], [92.4, 278139.0], [92.5, 278139.0], [92.6, 278139.0], [92.7, 278139.0], [92.8, 278139.0], [92.9, 278139.0], [93.0, 278139.0], [93.1, 278139.0], [93.2, 278139.0], [93.3, 278139.0], [93.4, 278260.0], [93.5, 278260.0], [93.6, 278260.0], [93.7, 278260.0], [93.8, 278260.0], [93.9, 278260.0], [94.0, 278260.0], [94.1, 278260.0], [94.2, 278260.0], [94.3, 278260.0], [94.4, 278260.0], [94.5, 278424.0], [94.6, 278424.0], [94.7, 278424.0], [94.8, 278424.0], [94.9, 278424.0], [95.0, 278424.0], [95.1, 278424.0], [95.2, 278424.0], [95.3, 278424.0], [95.4, 278424.0], [95.5, 278424.0], [95.6, 278597.0], [95.7, 278597.0], [95.8, 278597.0], [95.9, 278597.0], [96.0, 278597.0], [96.1, 278597.0], [96.2, 278597.0], [96.3, 278597.0], [96.4, 278597.0], [96.5, 278597.0], [96.6, 278597.0], [96.7, 278857.0], [96.8, 278857.0], [96.9, 278857.0], [97.0, 278857.0], [97.1, 278857.0], [97.2, 278857.0], [97.3, 278857.0], [97.4, 278857.0], [97.5, 278857.0], [97.6, 278857.0], [97.7, 278857.0], [97.8, 279030.0], [97.9, 279030.0], [98.0, 279030.0], [98.1, 279030.0], [98.2, 279030.0], [98.3, 279030.0], [98.4, 279030.0], [98.5, 279030.0], [98.6, 279030.0], [98.7, 279030.0], [98.8, 279030.0], [98.9, 279264.0], [99.0, 279264.0], [99.1, 279264.0], [99.2, 279264.0], [99.3, 279264.0], [99.4, 279264.0], [99.5, 279264.0], [99.6, 279264.0], [99.7, 279264.0], [99.8, 279264.0], [99.9, 279264.0], [100.0, 279264.0]], "isOverall": false, "label": "AI request completed", "isController": false}], "supportsControllersDiscrimination": true, "maxX": 100.0, "title": "Response Time Percentiles"}},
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
        data: {"result": {"minY": 1.0, "minX": 1700.0, "maxY": 6.0, "series": [{"data": [[136800.0, 1.0], [276900.0, 1.0], [277700.0, 1.0], [278500.0, 1.0], [193600.0, 1.0], [194800.0, 1.0], [195200.0, 1.0], [196000.0, 1.0], [215200.0, 2.0], [216000.0, 2.0], [216400.0, 1.0], [254000.0, 1.0], [255600.0, 1.0], [278400.0, 1.0], [279200.0, 1.0], [1700.0, 1.0], [196100.0, 2.0], [216100.0, 1.0], [216500.0, 1.0], [235700.0, 1.0], [254500.0, 1.0], [254900.0, 1.0], [255300.0, 1.0], [77300.0, 1.0], [96900.0, 1.0], [97100.0, 1.0], [97900.0, 1.0], [98300.0, 1.0], [117100.0, 1.0], [117300.0, 1.0], [118100.0, 1.0], [118300.0, 3.0], [277300.0, 2.0], [278100.0, 1.0], [194600.0, 1.0], [195800.0, 1.0], [215000.0, 1.0], [216200.0, 2.0], [216600.0, 1.0], [254600.0, 2.0], [278000.0, 1.0], [278800.0, 1.0], [25700.0, 1.0], [26000.0, 2.0], [27000.0, 6.0], [277500.0, 1.0], [46600.0, 1.0], [194700.0, 1.0], [195900.0, 1.0], [216300.0, 1.0], [216700.0, 1.0], [56600.0, 1.0], [58000.0, 2.0], [58300.0, 1.0], [58200.0, 2.0], [58400.0, 1.0], [254700.0, 1.0], [255100.0, 1.0], [255500.0, 1.0], [278200.0, 1.0], [279000.0, 1.0], [98000.0, 1.0], [96800.0, 1.0], [97000.0, 1.0], [97400.0, 1.0], [97800.0, 1.0], [98200.0, 1.0], [116400.0, 2.0], [117200.0, 2.0], [117600.0, 1.0], [118000.0, 1.0], [118200.0, 1.0]], "isOverall": false, "label": "AI request completed", "isController": false}], "supportsControllersDiscrimination": true, "granularity": 100, "maxX": 279200.0, "title": "Response Time Distribution"}},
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
        data: {"result": {"minY": 90.0, "minX": 2.0, "ticks": [[0, "Requests having \nresponse time <= 500ms"], [1, "Requests having \nresponse time > 500ms and <= 1,500ms"], [2, "Requests having \nresponse time > 1,500ms"], [3, "Requests in error"]], "maxY": 90.0, "series": [{"data": [], "color": "#9ACD32", "isOverall": false, "label": "Requests having \nresponse time <= 500ms", "isController": false}, {"data": [], "color": "yellow", "isOverall": false, "label": "Requests having \nresponse time > 500ms and <= 1,500ms", "isController": false}, {"data": [[2.0, 90.0]], "color": "orange", "isOverall": false, "label": "Requests having \nresponse time > 1,500ms", "isController": false}, {"data": [], "color": "#FF6347", "isOverall": false, "label": "Requests in error", "isController": false}], "supportsControllersDiscrimination": false, "maxX": 2.0, "title": "Synthetic Response Times Distribution"}},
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
        data: {"result": {"minY": 27.0, "minX": 1.796025E12, "maxY": 100.0, "series": [{"data": [[1.79602524E12, 100.0], [1.79602506E12, 100.0], [1.796025E12, 27.0], [1.79602518E12, 100.0], [1.79602512E12, 100.0], [1.7960253E12, 100.0]], "isOverall": false, "label": "Guests", "isController": false}], "supportsControllersDiscrimination": false, "granularity": 60000, "maxX": 1.7960253E12, "title": "Active Threads Over Time"}},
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
        data: {"result": {"minY": 1726.0, "minX": 27.0, "maxY": 163764.5056179775, "series": [{"data": [[100.0, 163764.5056179775], [27.0, 1726.0]], "isOverall": false, "label": "AI request completed", "isController": false}, {"data": [[99.18888888888888, 161964.07777777774]], "isOverall": false, "label": "AI request completed-Aggregated", "isController": false}], "supportsControllersDiscrimination": true, "maxX": 100.0, "title": "Time VS Threads"}},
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
        data : {"result": {"minY": 0.0, "minX": 1.796025E12, "maxY": 4.9E-324, "series": [{"data": [[1.79602524E12, 0.0], [1.79602506E12, 0.0], [1.796025E12, 0.0], [1.79602518E12, 0.0], [1.79602512E12, 0.0], [1.7960253E12, 0.0]], "isOverall": false, "label": "Bytes received per second", "isController": false}, {"data": [[1.79602524E12, 0.0], [1.79602506E12, 0.0], [1.796025E12, 0.0], [1.79602518E12, 0.0], [1.79602512E12, 0.0], [1.7960253E12, 0.0]], "isOverall": false, "label": "Bytes sent per second", "isController": false}], "supportsControllersDiscrimination": false, "granularity": 60000, "maxX": 1.7960253E12, "title": "Bytes Throughput Over Time"}},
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
        data: {"result": {"minY": 1726.0, "minX": 1.796025E12, "maxY": 268040.26086956525, "series": [{"data": [[1.79602524E12, 208890.8260869565], [1.79602506E12, 40758.76470588235], [1.796025E12, 1726.0], [1.79602518E12, 165269.5], [1.79602512E12, 107591.16666666669], [1.7960253E12, 268040.26086956525]], "isOverall": false, "label": "AI request completed", "isController": false}], "supportsControllersDiscrimination": true, "granularity": 60000, "maxX": 1.7960253E12, "title": "Response Time Over Time"}},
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
        data: {"result": {"minY": 0.0, "minX": 1.796025E12, "maxY": 4.9E-324, "series": [{"data": [[1.79602524E12, 0.0], [1.79602506E12, 0.0], [1.796025E12, 0.0], [1.79602518E12, 0.0], [1.79602512E12, 0.0], [1.7960253E12, 0.0]], "isOverall": false, "label": "AI request completed", "isController": false}], "supportsControllersDiscrimination": true, "granularity": 60000, "maxX": 1.7960253E12, "title": "Latencies Over Time"}},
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
        data: {"result": {"minY": 0.0, "minX": 1.796025E12, "maxY": 4.9E-324, "series": [{"data": [[1.79602524E12, 0.0], [1.79602506E12, 0.0], [1.796025E12, 0.0], [1.79602518E12, 0.0], [1.79602512E12, 0.0], [1.7960253E12, 0.0]], "isOverall": false, "label": "AI request completed", "isController": false}], "supportsControllersDiscrimination": true, "granularity": 60000, "maxX": 1.7960253E12, "title": "Connect Time Over Time"}},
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
        data: {"result": {"minY": 1726.0, "minX": 1.796025E12, "maxY": 279264.0, "series": [{"data": [[1.79602524E12, 235752.0], [1.79602506E12, 58405.0], [1.796025E12, 1726.0], [1.79602518E12, 193673.0], [1.79602512E12, 118361.0], [1.7960253E12, 279264.0]], "isOverall": false, "label": "Max", "isController": false}, {"data": [[1.79602524E12, 194690.0], [1.79602506E12, 25715.0], [1.796025E12, 1726.0], [1.79602518E12, 136866.0], [1.79602512E12, 77313.0], [1.7960253E12, 254090.0]], "isOverall": false, "label": "Min", "isController": false}, {"data": [[1.79602524E12, 216740.0], [1.79602506E12, 58326.6], [1.796025E12, 1726.0], [1.79602518E12, 193673.0], [1.79602512E12, 118346.5], [1.7960253E12, 278960.8]], "isOverall": false, "label": "90th percentile", "isController": false}, {"data": [[1.79602524E12, 235752.0], [1.79602506E12, 58405.0], [1.796025E12, 1726.0], [1.79602518E12, 193673.0], [1.79602512E12, 118361.0], [1.7960253E12, 279264.0]], "isOverall": false, "label": "99th percentile", "isController": false}, {"data": [[1.79602524E12, 215263.0], [1.79602506E12, 27098.0], [1.796025E12, 1726.0], [1.79602518E12, 165269.5], [1.79602512E12, 116467.0], [1.7960253E12, 277308.0]], "isOverall": false, "label": "Median", "isController": false}, {"data": [[1.79602524E12, 231957.59999999995], [1.79602506E12, 58405.0], [1.796025E12, 1726.0], [1.79602518E12, 193673.0], [1.79602512E12, 118359.0], [1.7960253E12, 279217.2]], "isOverall": false, "label": "95th percentile", "isController": false}], "supportsControllersDiscrimination": false, "granularity": 60000, "maxX": 1.7960253E12, "title": "Response Time Percentiles Over Time (successful requests only)"}},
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
    data: {"result": {"minY": 72576.0, "minX": 1.0, "maxY": 255477.0, "series": [{"data": [[1.0, 107089.5], [4.0, 255477.0], [2.0, 215245.5], [5.0, 206077.5], [3.0, 107729.0], [6.0, 72576.0]], "isOverall": false, "label": "Successes", "isController": false}], "supportsControllersDiscrimination": false, "granularity": 1000, "maxX": 6.0, "title": "Response Time Vs Request"}},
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
    data: {"result": {"minY": 0.0, "minX": 1.0, "maxY": 4.9E-324, "series": [{"data": [[1.0, 0.0], [4.0, 0.0], [2.0, 0.0], [5.0, 0.0], [3.0, 0.0], [6.0, 0.0]], "isOverall": false, "label": "Successes", "isController": false}], "supportsControllersDiscrimination": false, "granularity": 1000, "maxX": 6.0, "title": "Latencies Vs Request"}},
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
        data: {"result": {"minY": 1.5, "minX": 1.796025E12, "maxY": 1.5, "series": [{"data": [[1.796025E12, 1.5]], "isOverall": false, "label": "hitsPerSecond", "isController": false}], "supportsControllersDiscrimination": false, "granularity": 60000, "maxX": 1.796025E12, "title": "Hits Per Second"}},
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
        data: {"result": {"minY": 0.016666666666666666, "minX": 1.796025E12, "maxY": 0.4, "series": [{"data": [[1.79602524E12, 0.38333333333333336], [1.79602506E12, 0.2833333333333333], [1.796025E12, 0.016666666666666666], [1.79602518E12, 0.03333333333333333], [1.79602512E12, 0.4], [1.7960253E12, 0.38333333333333336]], "isOverall": false, "label": "200", "isController": false}], "supportsControllersDiscrimination": false, "granularity": 60000, "maxX": 1.7960253E12, "title": "Codes Per Second"}},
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
        data: {"result": {"minY": 0.016666666666666666, "minX": 1.796025E12, "maxY": 0.4, "series": [{"data": [[1.79602524E12, 0.38333333333333336], [1.79602506E12, 0.2833333333333333], [1.796025E12, 0.016666666666666666], [1.79602518E12, 0.03333333333333333], [1.79602512E12, 0.4], [1.7960253E12, 0.38333333333333336]], "isOverall": false, "label": "AI request completed-success", "isController": false}], "supportsControllersDiscrimination": true, "granularity": 60000, "maxX": 1.7960253E12, "title": "Transactions Per Second"}},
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
        data: {"result": {"minY": 0.016666666666666666, "minX": 1.796025E12, "maxY": 0.4, "series": [{"data": [[1.79602524E12, 0.38333333333333336], [1.79602506E12, 0.2833333333333333], [1.796025E12, 0.016666666666666666], [1.79602518E12, 0.03333333333333333], [1.79602512E12, 0.4], [1.7960253E12, 0.38333333333333336]], "isOverall": false, "label": "Transaction-success", "isController": false}, {"data": [], "isOverall": false, "label": "Transaction-failure", "isController": false}], "supportsControllersDiscrimination": true, "granularity": 60000, "maxX": 1.7960253E12, "title": "Total Transactions Per Second"}},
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

