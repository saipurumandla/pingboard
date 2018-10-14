(function () {
  var kind = document.getElementById('kind');
  var fields = document.querySelectorAll('.http');

  function update() {
    for (var i = 0; i < fields.length; i++) {
      fields[i].hidden = kind.value !== 'http';
    }
  }

  kind.addEventListener('change', update);
  update();
}());
