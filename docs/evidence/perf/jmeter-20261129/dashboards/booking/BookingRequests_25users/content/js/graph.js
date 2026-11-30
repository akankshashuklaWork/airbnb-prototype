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
        data: {"result": {"minY": 116.0, "minX": 0.0, "maxY": 693.0, "series": [{"data": [[0.0, 116.0], [0.1, 116.0], [0.2, 123.0], [0.3, 123.0], [0.4, 124.0], [0.5, 126.0], [0.6, 129.0], [0.7, 129.0], [0.8, 131.0], [0.9, 132.0], [1.0, 141.0], [1.1, 143.0], [1.2, 144.0], [1.3, 147.0], [1.4, 147.0], [1.5, 150.0], [1.6, 151.0], [1.7, 154.0], [1.8, 156.0], [1.9, 156.0], [2.0, 158.0], [2.1, 159.0], [2.2, 159.0], [2.3, 161.0], [2.4, 164.0], [2.5, 165.0], [2.6, 166.0], [2.7, 168.0], [2.8, 168.0], [2.9, 171.0], [3.0, 171.0], [3.1, 172.0], [3.2, 174.0], [3.3, 176.0], [3.4, 176.0], [3.5, 179.0], [3.6, 180.0], [3.7, 180.0], [3.8, 182.0], [3.9, 183.0], [4.0, 184.0], [4.1, 186.0], [4.2, 187.0], [4.3, 187.0], [4.4, 188.0], [4.5, 191.0], [4.6, 192.0], [4.7, 195.0], [4.8, 195.0], [4.9, 196.0], [5.0, 197.0], [5.1, 197.0], [5.2, 197.0], [5.3, 199.0], [5.4, 201.0], [5.5, 205.0], [5.6, 207.0], [5.7, 209.0], [5.8, 210.0], [5.9, 213.0], [6.0, 214.0], [6.1, 215.0], [6.2, 217.0], [6.3, 218.0], [6.4, 220.0], [6.5, 220.0], [6.6, 223.0], [6.7, 224.0], [6.8, 225.0], [6.9, 226.0], [7.0, 228.0], [7.1, 229.0], [7.2, 232.0], [7.3, 234.0], [7.4, 234.0], [7.5, 237.0], [7.6, 238.0], [7.7, 239.0], [7.8, 242.0], [7.9, 242.0], [8.0, 245.0], [8.1, 247.0], [8.2, 249.0], [8.3, 252.0], [8.4, 254.0], [8.5, 256.0], [8.6, 256.0], [8.7, 257.0], [8.8, 261.0], [8.9, 263.0], [9.0, 263.0], [9.1, 268.0], [9.2, 268.0], [9.3, 268.0], [9.4, 272.0], [9.5, 275.0], [9.6, 276.0], [9.7, 279.0], [9.8, 280.0], [9.9, 281.0], [10.0, 282.0], [10.1, 283.0], [10.2, 283.0], [10.3, 284.0], [10.4, 285.0], [10.5, 285.0], [10.6, 285.0], [10.7, 287.0], [10.8, 287.0], [10.9, 288.0], [11.0, 290.0], [11.1, 290.0], [11.2, 294.0], [11.3, 295.0], [11.4, 295.0], [11.5, 298.0], [11.6, 299.0], [11.7, 299.0], [11.8, 300.0], [11.9, 301.0], [12.0, 303.0], [12.1, 305.0], [12.2, 306.0], [12.3, 308.0], [12.4, 308.0], [12.5, 310.0], [12.6, 313.0], [12.7, 313.0], [12.8, 315.0], [12.9, 315.0], [13.0, 316.0], [13.1, 316.0], [13.2, 316.0], [13.3, 317.0], [13.4, 318.0], [13.5, 320.0], [13.6, 321.0], [13.7, 323.0], [13.8, 324.0], [13.9, 325.0], [14.0, 327.0], [14.1, 327.0], [14.2, 329.0], [14.3, 330.0], [14.4, 330.0], [14.5, 331.0], [14.6, 332.0], [14.7, 333.0], [14.8, 333.0], [14.9, 333.0], [15.0, 333.0], [15.1, 334.0], [15.2, 335.0], [15.3, 335.0], [15.4, 336.0], [15.5, 336.0], [15.6, 336.0], [15.7, 337.0], [15.8, 337.0], [15.9, 338.0], [16.0, 338.0], [16.1, 338.0], [16.2, 339.0], [16.3, 339.0], [16.4, 340.0], [16.5, 341.0], [16.6, 341.0], [16.7, 344.0], [16.8, 345.0], [16.9, 346.0], [17.0, 346.0], [17.1, 347.0], [17.2, 347.0], [17.3, 348.0], [17.4, 348.0], [17.5, 349.0], [17.6, 350.0], [17.7, 350.0], [17.8, 352.0], [17.9, 353.0], [18.0, 354.0], [18.1, 355.0], [18.2, 356.0], [18.3, 357.0], [18.4, 357.0], [18.5, 358.0], [18.6, 358.0], [18.7, 358.0], [18.8, 359.0], [18.9, 359.0], [19.0, 360.0], [19.1, 360.0], [19.2, 361.0], [19.3, 361.0], [19.4, 361.0], [19.5, 362.0], [19.6, 362.0], [19.7, 362.0], [19.8, 363.0], [19.9, 363.0], [20.0, 364.0], [20.1, 364.0], [20.2, 365.0], [20.3, 365.0], [20.4, 365.0], [20.5, 366.0], [20.6, 367.0], [20.7, 367.0], [20.8, 367.0], [20.9, 367.0], [21.0, 368.0], [21.1, 368.0], [21.2, 369.0], [21.3, 369.0], [21.4, 370.0], [21.5, 370.0], [21.6, 370.0], [21.7, 371.0], [21.8, 371.0], [21.9, 371.0], [22.0, 371.0], [22.1, 372.0], [22.2, 372.0], [22.3, 372.0], [22.4, 373.0], [22.5, 373.0], [22.6, 374.0], [22.7, 374.0], [22.8, 375.0], [22.9, 375.0], [23.0, 375.0], [23.1, 376.0], [23.2, 376.0], [23.3, 376.0], [23.4, 376.0], [23.5, 377.0], [23.6, 377.0], [23.7, 377.0], [23.8, 377.0], [23.9, 378.0], [24.0, 378.0], [24.1, 378.0], [24.2, 378.0], [24.3, 379.0], [24.4, 379.0], [24.5, 380.0], [24.6, 380.0], [24.7, 380.0], [24.8, 381.0], [24.9, 381.0], [25.0, 381.0], [25.1, 381.0], [25.2, 381.0], [25.3, 382.0], [25.4, 383.0], [25.5, 383.0], [25.6, 383.0], [25.7, 384.0], [25.8, 384.0], [25.9, 385.0], [26.0, 385.0], [26.1, 385.0], [26.2, 386.0], [26.3, 386.0], [26.4, 387.0], [26.5, 387.0], [26.6, 387.0], [26.7, 388.0], [26.8, 388.0], [26.9, 388.0], [27.0, 388.0], [27.1, 389.0], [27.2, 389.0], [27.3, 389.0], [27.4, 389.0], [27.5, 390.0], [27.6, 390.0], [27.7, 390.0], [27.8, 391.0], [27.9, 391.0], [28.0, 391.0], [28.1, 392.0], [28.2, 392.0], [28.3, 392.0], [28.4, 392.0], [28.5, 393.0], [28.6, 393.0], [28.7, 393.0], [28.8, 393.0], [28.9, 394.0], [29.0, 394.0], [29.1, 394.0], [29.2, 394.0], [29.3, 394.0], [29.4, 395.0], [29.5, 395.0], [29.6, 395.0], [29.7, 395.0], [29.8, 396.0], [29.9, 396.0], [30.0, 396.0], [30.1, 397.0], [30.2, 397.0], [30.3, 397.0], [30.4, 397.0], [30.5, 398.0], [30.6, 398.0], [30.7, 398.0], [30.8, 398.0], [30.9, 398.0], [31.0, 399.0], [31.1, 399.0], [31.2, 400.0], [31.3, 400.0], [31.4, 400.0], [31.5, 400.0], [31.6, 401.0], [31.7, 401.0], [31.8, 401.0], [31.9, 401.0], [32.0, 402.0], [32.1, 403.0], [32.2, 403.0], [32.3, 404.0], [32.4, 404.0], [32.5, 404.0], [32.6, 405.0], [32.7, 405.0], [32.8, 405.0], [32.9, 405.0], [33.0, 405.0], [33.1, 405.0], [33.2, 406.0], [33.3, 406.0], [33.4, 406.0], [33.5, 406.0], [33.6, 407.0], [33.7, 407.0], [33.8, 407.0], [33.9, 407.0], [34.0, 407.0], [34.1, 407.0], [34.2, 407.0], [34.3, 407.0], [34.4, 408.0], [34.5, 408.0], [34.6, 408.0], [34.7, 409.0], [34.8, 409.0], [34.9, 409.0], [35.0, 409.0], [35.1, 409.0], [35.2, 409.0], [35.3, 410.0], [35.4, 410.0], [35.5, 410.0], [35.6, 410.0], [35.7, 410.0], [35.8, 411.0], [35.9, 411.0], [36.0, 411.0], [36.1, 411.0], [36.2, 411.0], [36.3, 411.0], [36.4, 412.0], [36.5, 412.0], [36.6, 412.0], [36.7, 412.0], [36.8, 412.0], [36.9, 412.0], [37.0, 412.0], [37.1, 412.0], [37.2, 413.0], [37.3, 413.0], [37.4, 413.0], [37.5, 413.0], [37.6, 413.0], [37.7, 414.0], [37.8, 414.0], [37.9, 414.0], [38.0, 414.0], [38.1, 414.0], [38.2, 415.0], [38.3, 415.0], [38.4, 415.0], [38.5, 415.0], [38.6, 415.0], [38.7, 415.0], [38.8, 415.0], [38.9, 415.0], [39.0, 415.0], [39.1, 415.0], [39.2, 415.0], [39.3, 416.0], [39.4, 416.0], [39.5, 416.0], [39.6, 416.0], [39.7, 416.0], [39.8, 416.0], [39.9, 417.0], [40.0, 417.0], [40.1, 418.0], [40.2, 418.0], [40.3, 418.0], [40.4, 419.0], [40.5, 419.0], [40.6, 419.0], [40.7, 419.0], [40.8, 419.0], [40.9, 419.0], [41.0, 419.0], [41.1, 419.0], [41.2, 420.0], [41.3, 420.0], [41.4, 420.0], [41.5, 420.0], [41.6, 420.0], [41.7, 421.0], [41.8, 421.0], [41.9, 421.0], [42.0, 421.0], [42.1, 421.0], [42.2, 421.0], [42.3, 422.0], [42.4, 422.0], [42.5, 422.0], [42.6, 423.0], [42.7, 423.0], [42.8, 423.0], [42.9, 423.0], [43.0, 423.0], [43.1, 424.0], [43.2, 424.0], [43.3, 424.0], [43.4, 424.0], [43.5, 424.0], [43.6, 425.0], [43.7, 425.0], [43.8, 425.0], [43.9, 425.0], [44.0, 425.0], [44.1, 426.0], [44.2, 426.0], [44.3, 426.0], [44.4, 426.0], [44.5, 427.0], [44.6, 427.0], [44.7, 427.0], [44.8, 427.0], [44.9, 427.0], [45.0, 427.0], [45.1, 428.0], [45.2, 428.0], [45.3, 428.0], [45.4, 428.0], [45.5, 428.0], [45.6, 428.0], [45.7, 428.0], [45.8, 429.0], [45.9, 429.0], [46.0, 429.0], [46.1, 429.0], [46.2, 429.0], [46.3, 429.0], [46.4, 430.0], [46.5, 430.0], [46.6, 430.0], [46.7, 430.0], [46.8, 430.0], [46.9, 430.0], [47.0, 431.0], [47.1, 431.0], [47.2, 431.0], [47.3, 431.0], [47.4, 431.0], [47.5, 432.0], [47.6, 432.0], [47.7, 432.0], [47.8, 433.0], [47.9, 433.0], [48.0, 433.0], [48.1, 433.0], [48.2, 433.0], [48.3, 433.0], [48.4, 433.0], [48.5, 434.0], [48.6, 434.0], [48.7, 434.0], [48.8, 434.0], [48.9, 434.0], [49.0, 435.0], [49.1, 435.0], [49.2, 436.0], [49.3, 436.0], [49.4, 436.0], [49.5, 436.0], [49.6, 436.0], [49.7, 436.0], [49.8, 436.0], [49.9, 436.0], [50.0, 437.0], [50.1, 437.0], [50.2, 438.0], [50.3, 438.0], [50.4, 438.0], [50.5, 438.0], [50.6, 438.0], [50.7, 439.0], [50.8, 439.0], [50.9, 439.0], [51.0, 439.0], [51.1, 440.0], [51.2, 440.0], [51.3, 441.0], [51.4, 441.0], [51.5, 441.0], [51.6, 442.0], [51.7, 442.0], [51.8, 442.0], [51.9, 442.0], [52.0, 442.0], [52.1, 442.0], [52.2, 442.0], [52.3, 443.0], [52.4, 443.0], [52.5, 443.0], [52.6, 443.0], [52.7, 443.0], [52.8, 443.0], [52.9, 443.0], [53.0, 443.0], [53.1, 444.0], [53.2, 444.0], [53.3, 444.0], [53.4, 444.0], [53.5, 445.0], [53.6, 445.0], [53.7, 445.0], [53.8, 445.0], [53.9, 446.0], [54.0, 446.0], [54.1, 446.0], [54.2, 447.0], [54.3, 447.0], [54.4, 447.0], [54.5, 447.0], [54.6, 447.0], [54.7, 447.0], [54.8, 448.0], [54.9, 448.0], [55.0, 448.0], [55.1, 448.0], [55.2, 448.0], [55.3, 448.0], [55.4, 448.0], [55.5, 448.0], [55.6, 448.0], [55.7, 449.0], [55.8, 449.0], [55.9, 449.0], [56.0, 449.0], [56.1, 449.0], [56.2, 450.0], [56.3, 450.0], [56.4, 450.0], [56.5, 450.0], [56.6, 450.0], [56.7, 451.0], [56.8, 451.0], [56.9, 451.0], [57.0, 452.0], [57.1, 452.0], [57.2, 453.0], [57.3, 453.0], [57.4, 453.0], [57.5, 453.0], [57.6, 453.0], [57.7, 453.0], [57.8, 453.0], [57.9, 453.0], [58.0, 454.0], [58.1, 454.0], [58.2, 455.0], [58.3, 455.0], [58.4, 455.0], [58.5, 455.0], [58.6, 456.0], [58.7, 456.0], [58.8, 456.0], [58.9, 456.0], [59.0, 457.0], [59.1, 457.0], [59.2, 457.0], [59.3, 457.0], [59.4, 458.0], [59.5, 458.0], [59.6, 458.0], [59.7, 459.0], [59.8, 459.0], [59.9, 460.0], [60.0, 460.0], [60.1, 460.0], [60.2, 460.0], [60.3, 460.0], [60.4, 460.0], [60.5, 461.0], [60.6, 461.0], [60.7, 461.0], [60.8, 462.0], [60.9, 462.0], [61.0, 462.0], [61.1, 462.0], [61.2, 463.0], [61.3, 463.0], [61.4, 463.0], [61.5, 463.0], [61.6, 464.0], [61.7, 464.0], [61.8, 464.0], [61.9, 464.0], [62.0, 464.0], [62.1, 464.0], [62.2, 464.0], [62.3, 465.0], [62.4, 465.0], [62.5, 465.0], [62.6, 465.0], [62.7, 465.0], [62.8, 466.0], [62.9, 466.0], [63.0, 466.0], [63.1, 466.0], [63.2, 466.0], [63.3, 466.0], [63.4, 467.0], [63.5, 467.0], [63.6, 467.0], [63.7, 467.0], [63.8, 467.0], [63.9, 467.0], [64.0, 468.0], [64.1, 468.0], [64.2, 468.0], [64.3, 469.0], [64.4, 469.0], [64.5, 469.0], [64.6, 469.0], [64.7, 469.0], [64.8, 469.0], [64.9, 469.0], [65.0, 470.0], [65.1, 470.0], [65.2, 470.0], [65.3, 471.0], [65.4, 471.0], [65.5, 471.0], [65.6, 471.0], [65.7, 471.0], [65.8, 471.0], [65.9, 472.0], [66.0, 472.0], [66.1, 473.0], [66.2, 473.0], [66.3, 473.0], [66.4, 473.0], [66.5, 473.0], [66.6, 474.0], [66.7, 474.0], [66.8, 474.0], [66.9, 474.0], [67.0, 475.0], [67.1, 475.0], [67.2, 475.0], [67.3, 475.0], [67.4, 475.0], [67.5, 476.0], [67.6, 476.0], [67.7, 476.0], [67.8, 476.0], [67.9, 477.0], [68.0, 477.0], [68.1, 477.0], [68.2, 478.0], [68.3, 478.0], [68.4, 478.0], [68.5, 478.0], [68.6, 479.0], [68.7, 479.0], [68.8, 479.0], [68.9, 479.0], [69.0, 479.0], [69.1, 479.0], [69.2, 480.0], [69.3, 480.0], [69.4, 480.0], [69.5, 480.0], [69.6, 481.0], [69.7, 481.0], [69.8, 481.0], [69.9, 481.0], [70.0, 482.0], [70.1, 482.0], [70.2, 482.0], [70.3, 482.0], [70.4, 483.0], [70.5, 483.0], [70.6, 483.0], [70.7, 484.0], [70.8, 484.0], [70.9, 485.0], [71.0, 485.0], [71.1, 485.0], [71.2, 486.0], [71.3, 486.0], [71.4, 486.0], [71.5, 486.0], [71.6, 486.0], [71.7, 486.0], [71.8, 487.0], [71.9, 487.0], [72.0, 487.0], [72.1, 488.0], [72.2, 488.0], [72.3, 488.0], [72.4, 488.0], [72.5, 488.0], [72.6, 489.0], [72.7, 489.0], [72.8, 489.0], [72.9, 489.0], [73.0, 489.0], [73.1, 489.0], [73.2, 490.0], [73.3, 490.0], [73.4, 491.0], [73.5, 491.0], [73.6, 491.0], [73.7, 492.0], [73.8, 492.0], [73.9, 492.0], [74.0, 493.0], [74.1, 493.0], [74.2, 493.0], [74.3, 493.0], [74.4, 494.0], [74.5, 494.0], [74.6, 494.0], [74.7, 495.0], [74.8, 496.0], [74.9, 496.0], [75.0, 496.0], [75.1, 496.0], [75.2, 497.0], [75.3, 497.0], [75.4, 498.0], [75.5, 498.0], [75.6, 499.0], [75.7, 499.0], [75.8, 499.0], [75.9, 499.0], [76.0, 499.0], [76.1, 499.0], [76.2, 499.0], [76.3, 500.0], [76.4, 500.0], [76.5, 500.0], [76.6, 500.0], [76.7, 500.0], [76.8, 500.0], [76.9, 501.0], [77.0, 501.0], [77.1, 501.0], [77.2, 501.0], [77.3, 501.0], [77.4, 501.0], [77.5, 502.0], [77.6, 503.0], [77.7, 503.0], [77.8, 503.0], [77.9, 504.0], [78.0, 504.0], [78.1, 504.0], [78.2, 504.0], [78.3, 504.0], [78.4, 505.0], [78.5, 505.0], [78.6, 505.0], [78.7, 505.0], [78.8, 506.0], [78.9, 506.0], [79.0, 506.0], [79.1, 507.0], [79.2, 508.0], [79.3, 508.0], [79.4, 508.0], [79.5, 508.0], [79.6, 509.0], [79.7, 509.0], [79.8, 509.0], [79.9, 510.0], [80.0, 510.0], [80.1, 510.0], [80.2, 510.0], [80.3, 511.0], [80.4, 511.0], [80.5, 511.0], [80.6, 511.0], [80.7, 512.0], [80.8, 512.0], [80.9, 512.0], [81.0, 513.0], [81.1, 513.0], [81.2, 513.0], [81.3, 513.0], [81.4, 513.0], [81.5, 513.0], [81.6, 513.0], [81.7, 513.0], [81.8, 514.0], [81.9, 514.0], [82.0, 514.0], [82.1, 515.0], [82.2, 515.0], [82.3, 515.0], [82.4, 515.0], [82.5, 516.0], [82.6, 516.0], [82.7, 517.0], [82.8, 517.0], [82.9, 517.0], [83.0, 518.0], [83.1, 518.0], [83.2, 518.0], [83.3, 518.0], [83.4, 518.0], [83.5, 519.0], [83.6, 519.0], [83.7, 519.0], [83.8, 519.0], [83.9, 519.0], [84.0, 519.0], [84.1, 520.0], [84.2, 520.0], [84.3, 520.0], [84.4, 520.0], [84.5, 521.0], [84.6, 521.0], [84.7, 521.0], [84.8, 521.0], [84.9, 522.0], [85.0, 523.0], [85.1, 523.0], [85.2, 523.0], [85.3, 524.0], [85.4, 525.0], [85.5, 525.0], [85.6, 525.0], [85.7, 525.0], [85.8, 526.0], [85.9, 526.0], [86.0, 527.0], [86.1, 527.0], [86.2, 528.0], [86.3, 528.0], [86.4, 528.0], [86.5, 528.0], [86.6, 528.0], [86.7, 529.0], [86.8, 529.0], [86.9, 530.0], [87.0, 530.0], [87.1, 531.0], [87.2, 531.0], [87.3, 531.0], [87.4, 532.0], [87.5, 532.0], [87.6, 533.0], [87.7, 534.0], [87.8, 535.0], [87.9, 535.0], [88.0, 535.0], [88.1, 535.0], [88.2, 535.0], [88.3, 536.0], [88.4, 536.0], [88.5, 536.0], [88.6, 537.0], [88.7, 538.0], [88.8, 538.0], [88.9, 539.0], [89.0, 539.0], [89.1, 539.0], [89.2, 540.0], [89.3, 540.0], [89.4, 541.0], [89.5, 541.0], [89.6, 541.0], [89.7, 541.0], [89.8, 541.0], [89.9, 542.0], [90.0, 543.0], [90.1, 544.0], [90.2, 544.0], [90.3, 544.0], [90.4, 545.0], [90.5, 545.0], [90.6, 546.0], [90.7, 547.0], [90.8, 548.0], [90.9, 548.0], [91.0, 548.0], [91.1, 549.0], [91.2, 549.0], [91.3, 550.0], [91.4, 550.0], [91.5, 551.0], [91.6, 552.0], [91.7, 552.0], [91.8, 552.0], [91.9, 552.0], [92.0, 553.0], [92.1, 553.0], [92.2, 553.0], [92.3, 554.0], [92.4, 555.0], [92.5, 555.0], [92.6, 555.0], [92.7, 556.0], [92.8, 556.0], [92.9, 558.0], [93.0, 558.0], [93.1, 559.0], [93.2, 560.0], [93.3, 560.0], [93.4, 561.0], [93.5, 562.0], [93.6, 562.0], [93.7, 563.0], [93.8, 563.0], [93.9, 564.0], [94.0, 565.0], [94.1, 565.0], [94.2, 567.0], [94.3, 568.0], [94.4, 569.0], [94.5, 571.0], [94.6, 573.0], [94.7, 576.0], [94.8, 576.0], [94.9, 576.0], [95.0, 577.0], [95.1, 577.0], [95.2, 578.0], [95.3, 579.0], [95.4, 581.0], [95.5, 581.0], [95.6, 581.0], [95.7, 582.0], [95.8, 583.0], [95.9, 584.0], [96.0, 585.0], [96.1, 587.0], [96.2, 588.0], [96.3, 589.0], [96.4, 591.0], [96.5, 592.0], [96.6, 593.0], [96.7, 593.0], [96.8, 594.0], [96.9, 596.0], [97.0, 598.0], [97.1, 599.0], [97.2, 600.0], [97.3, 601.0], [97.4, 601.0], [97.5, 601.0], [97.6, 602.0], [97.7, 603.0], [97.8, 606.0], [97.9, 610.0], [98.0, 611.0], [98.1, 612.0], [98.2, 616.0], [98.3, 618.0], [98.4, 618.0], [98.5, 622.0], [98.6, 629.0], [98.7, 636.0], [98.8, 642.0], [98.9, 644.0], [99.0, 646.0], [99.1, 648.0], [99.2, 653.0], [99.3, 665.0], [99.4, 668.0], [99.5, 671.0], [99.6, 673.0], [99.7, 679.0], [99.8, 682.0], [99.9, 692.0]], "isOverall": false, "label": "POST /bookings/request", "isController": false}], "supportsControllersDiscrimination": true, "maxX": 100.0, "title": "Response Time Percentiles"}},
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
        data: {"result": {"minY": 47.0, "minX": 100.0, "maxY": 735.0, "series": [{"data": [[300.0, 316.0], [600.0, 47.0], [100.0, 87.0], [200.0, 105.0], [400.0, 735.0], [500.0, 340.0]], "isOverall": false, "label": "POST /bookings/request", "isController": false}], "supportsControllersDiscrimination": true, "granularity": 100, "maxX": 600.0, "title": "Response Time Distribution"}},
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
        data: {"result": {"minY": 377.0, "minX": 0.0, "ticks": [[0, "Requests having \nresponse time <= 500ms"], [1, "Requests having \nresponse time > 500ms and <= 1,500ms"], [2, "Requests having \nresponse time > 1,500ms"], [3, "Requests in error"]], "maxY": 1253.0, "series": [{"data": [[0.0, 1253.0]], "color": "#9ACD32", "isOverall": false, "label": "Requests having \nresponse time <= 500ms", "isController": false}, {"data": [[1.0, 377.0]], "color": "yellow", "isOverall": false, "label": "Requests having \nresponse time > 500ms and <= 1,500ms", "isController": false}, {"data": [], "color": "orange", "isOverall": false, "label": "Requests having \nresponse time > 1,500ms", "isController": false}, {"data": [], "color": "#FF6347", "isOverall": false, "label": "Requests in error", "isController": false}], "supportsControllersDiscrimination": false, "maxX": 1.0, "title": "Synthetic Response Times Distribution"}},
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
        data: {"result": {"minY": 19.86602870813398, "minX": 1.79601258E12, "maxY": 24.781353135313527, "series": [{"data": [[1.79601264E12, 24.781353135313527], [1.79601258E12, 19.86602870813398]], "isOverall": false, "label": "Booking guests", "isController": false}], "supportsControllersDiscrimination": false, "granularity": 60000, "maxX": 1.79601264E12, "title": "Active Threads Over Time"}},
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
        data: {"result": {"minY": 128.45454545454544, "minX": 5.0, "maxY": 455.19527896995675, "series": [{"data": [[8.0, 179.72727272727275], [9.0, 258.3333333333333], [10.0, 172.2727272727273], [11.0, 200.58333333333334], [12.0, 199.33333333333331], [13.0, 249.57142857142856], [14.0, 211.35714285714286], [15.0, 222.38461538461536], [16.0, 240.46666666666664], [17.0, 253.36363636363637], [18.0, 303.5333333333333], [19.0, 300.58333333333337], [5.0, 248.85714285714283], [20.0, 311.23076923076917], [21.0, 319.0909090909091], [22.0, 415.2], [23.0, 381.73333333333335], [6.0, 181.57142857142856], [24.0, 400.0], [25.0, 455.19527896995675], [7.0, 128.45454545454544]], "isOverall": false, "label": "POST /bookings/request", "isController": false}, {"data": [[23.520858895705512, 426.9122699386501]], "isOverall": false, "label": "POST /bookings/request-Aggregated", "isController": false}], "supportsControllersDiscrimination": true, "maxX": 25.0, "title": "Time VS Threads"}},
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
        data : {"result": {"minY": 2828.4666666666667, "minX": 1.79601258E12, "maxY": 10746.4, "series": [{"data": [[1.79601264E12, 8201.2], [1.79601258E12, 2828.4666666666667]], "isOverall": false, "label": "Bytes received per second", "isController": false}, {"data": [[1.79601264E12, 10746.4], [1.79601258E12, 3706.266666666667]], "isOverall": false, "label": "Bytes sent per second", "isController": false}], "supportsControllersDiscrimination": false, "granularity": 60000, "maxX": 1.79601264E12, "title": "Bytes Throughput Over Time"}},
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
        data: {"result": {"minY": 346.80382775119637, "minX": 1.79601258E12, "maxY": 454.5404290429045, "series": [{"data": [[1.79601264E12, 454.5404290429045], [1.79601258E12, 346.80382775119637]], "isOverall": false, "label": "POST /bookings/request", "isController": false}], "supportsControllersDiscrimination": true, "granularity": 60000, "maxX": 1.79601264E12, "title": "Response Time Over Time"}},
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
        data: {"result": {"minY": 346.7607655502396, "minX": 1.79601258E12, "maxY": 454.5206270627066, "series": [{"data": [[1.79601264E12, 454.5206270627066], [1.79601258E12, 346.7607655502396]], "isOverall": false, "label": "POST /bookings/request", "isController": false}], "supportsControllersDiscrimination": true, "granularity": 60000, "maxX": 1.79601264E12, "title": "Latencies Over Time"}},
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
        data: {"result": {"minY": 0.0, "minX": 1.79601258E12, "maxY": 0.4066985645933018, "series": [{"data": [[1.79601264E12, 0.0], [1.79601258E12, 0.4066985645933018]], "isOverall": false, "label": "POST /bookings/request", "isController": false}], "supportsControllersDiscrimination": true, "granularity": 60000, "maxX": 1.79601264E12, "title": "Connect Time Over Time"}},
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
        data: {"result": {"minY": 116.0, "minX": 1.79601258E12, "maxY": 693.0, "series": [{"data": [[1.79601264E12, 692.0], [1.79601258E12, 693.0]], "isOverall": false, "label": "Max", "isController": false}, {"data": [[1.79601264E12, 225.0], [1.79601258E12, 116.0]], "isOverall": false, "label": "Min", "isController": false}, {"data": [[1.79601264E12, 547.0], [1.79601258E12, 521.4000000000001]], "isOverall": false, "label": "90th percentile", "isController": false}, {"data": [[1.79601264E12, 646.0], [1.79601258E12, 642.6800000000001]], "isOverall": false, "label": "99th percentile", "isController": false}, {"data": [[1.79601264E12, 450.0], [1.79601258E12, 346.0]], "isOverall": false, "label": "Median", "isController": false}, {"data": [[1.79601264E12, 577.0], [1.79601258E12, 581.4999999999995]], "isOverall": false, "label": "95th percentile", "isController": false}], "supportsControllersDiscrimination": false, "granularity": 60000, "maxX": 1.79601264E12, "title": "Response Time Percentiles Over Time (successful requests only)"}},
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
    data: {"result": {"minY": 132.0, "minX": 29.0, "maxY": 503.0, "series": [{"data": [[40.0, 495.5], [50.0, 435.5], [51.0, 479.0], [52.0, 464.5], [53.0, 469.0], [54.0, 443.0], [55.0, 434.5], [57.0, 176.0], [56.0, 503.0], [60.0, 280.5], [67.0, 407.0], [65.0, 413.0], [74.0, 443.5], [73.0, 427.0], [29.0, 132.0]], "isOverall": false, "label": "Successes", "isController": false}], "supportsControllersDiscrimination": false, "granularity": 1000, "maxX": 74.0, "title": "Response Time Vs Request"}},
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
    data: {"result": {"minY": 132.0, "minX": 29.0, "maxY": 503.0, "series": [{"data": [[40.0, 495.5], [50.0, 435.5], [51.0, 479.0], [52.0, 464.5], [53.0, 469.0], [54.0, 443.0], [55.0, 434.5], [57.0, 176.0], [56.0, 503.0], [60.0, 280.5], [67.0, 407.0], [65.0, 413.0], [74.0, 443.5], [73.0, 427.0], [29.0, 132.0]], "isOverall": false, "label": "Successes", "isController": false}], "supportsControllersDiscrimination": false, "granularity": 1000, "maxX": 74.0, "title": "Latencies Vs Request"}},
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
        data: {"result": {"minY": 7.383333333333334, "minX": 1.79601258E12, "maxY": 19.783333333333335, "series": [{"data": [[1.79601264E12, 19.783333333333335], [1.79601258E12, 7.383333333333334]], "isOverall": false, "label": "hitsPerSecond", "isController": false}], "supportsControllersDiscrimination": false, "granularity": 60000, "maxX": 1.79601264E12, "title": "Hits Per Second"}},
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
        data: {"result": {"minY": 6.966666666666667, "minX": 1.79601258E12, "maxY": 20.2, "series": [{"data": [[1.79601264E12, 20.2], [1.79601258E12, 6.966666666666667]], "isOverall": false, "label": "202", "isController": false}], "supportsControllersDiscrimination": false, "granularity": 60000, "maxX": 1.79601264E12, "title": "Codes Per Second"}},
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
        data: {"result": {"minY": 6.966666666666667, "minX": 1.79601258E12, "maxY": 20.2, "series": [{"data": [[1.79601264E12, 20.2], [1.79601258E12, 6.966666666666667]], "isOverall": false, "label": "POST /bookings/request-success", "isController": false}], "supportsControllersDiscrimination": true, "granularity": 60000, "maxX": 1.79601264E12, "title": "Transactions Per Second"}},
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
        data: {"result": {"minY": 6.966666666666667, "minX": 1.79601258E12, "maxY": 20.2, "series": [{"data": [[1.79601264E12, 20.2], [1.79601258E12, 6.966666666666667]], "isOverall": false, "label": "Transaction-success", "isController": false}, {"data": [], "isOverall": false, "label": "Transaction-failure", "isController": false}], "supportsControllersDiscrimination": true, "granularity": 60000, "maxX": 1.79601264E12, "title": "Total Transactions Per Second"}},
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

