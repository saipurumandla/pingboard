(function () {
  var kind = document.getElementById('kind');
  var fields = document.querySelectorAll('[data-kind]');

  function update() {
    for (var i = 0; i < fields.length; i++) {
      var kinds = fields[i].getAttribute('data-kind').split(' ');
      fields[i].hidden = kinds.indexOf(kind.value) === -1;
    }
  }

  kind.addEventListener('change', update);
  update();
}());
