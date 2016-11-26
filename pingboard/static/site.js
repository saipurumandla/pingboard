(function () {
  var canvas = document.getElementById('chart');
  if (!canvas) {
    return;
  }
  var data = JSON.parse(canvas.getAttribute('data-chart'));

  new Chart(canvas, {
    type: 'line',
    data: {
      labels: data.labels,
      datasets: [{
        label: 'ms',
        data: data.ms,
        borderColor: '#0b5c8e',
        backgroundColor: '#0b5c8e',
        borderWidth: 2,
        pointRadius: 1,
        pointHitRadius: 8,
        lineTension: 0,
        fill: false
      }, {
        label: 'failed checks',
        data: data.failed.map(function (n) { return n ? 0 : null; }),
        borderColor: '#b3261e',
        backgroundColor: '#b3261e',
        pointRadius: 4,
        pointStyle: 'rect',
        showLine: false,
        fill: false
      }]
    },
    options: {
      animation: false,
      maintainAspectRatio: false,
      legend: { display: false },
      tooltips: {
        callbacks: {
          label: function (item) {
            if (item.datasetIndex === 1) {
              return data.failed[item.index] + ' failed';
            }
            return item.yLabel + ' ms';
          }
        }
      },
      scales: {
        xAxes: [{
          gridLines: { display: false },
          ticks: { autoSkip: true, maxTicksLimit: 8, maxRotation: 0 }
        }],
        yAxes: [{ ticks: { beginAtZero: true, maxTicksLimit: 6 } }]
      }
    }
  });
}());
