const root = 'https://raw.githubusercontent.com/m5stack/uiflow-micropython/a61a29409f09f1f4bebae05e15c4bd6dcc4956b6/examples/';

const examples = {
  "dof10-accel": {
    "name": "DoF10 accel",
    "attachment": "dof10",
    "path": "unit/dof10/cores3_unit_dof10_accel_example.py",
    "bytes": 5918,
    "sha256": "f78ad3c89410503b876708635f79eedda03adc84da4a1db20aeb7eb1307b8583"
  },
  "dof10-pressure": {
    "name": "DoF10 pressure",
    "attachment": "dof10",
    "path": "unit/dof10/cores3_unit_dof10_barometer_example.py",
    "bytes": 3803,
    "sha256": "2776a393cf1cd345d9595c3d2e61587d645ac94c2a1727078631785f0ff3c281"
  },
  "bmm350": {
    "name": "BMM350",
    "attachment": "bmm350",
    "path": "unit/bmm350/cores3_unit_bmm350_example.py",
    "bytes": 5955,
    "sha256": "d75be26d58075b2be8a724a2da7299194067ea8dda5ca924c402a937db2dd035"
  },
  "dof6": {
    "name": "DoF6",
    "attachment": "dof6",
    "path": "unit/dof6/cores3_unit_dof6_example.py",
    "bytes": 3433,
    "sha256": "c16d74417be169a53992776daf44ed8534ab15227d73e1c46266734f65ef0921"
  },
  "dof9": {
    "name": "DoF9",
    "attachment": "dof9",
    "path": "unit/dof9/cores3_unit_dof9_example.py",
    "bytes": 2576,
    "sha256": "a1e1f42bb03788aac60478acafafe8ff64297ba625390f7223a17f308d00e50d"
  }
};

export function dofBoard(attachment) {
  return ['dof6','dof9','dof10','bmm350'].includes(attachment) ? `m5stack-cores3+${attachment}` : null;
}

export function dofExample(id) {
  const row = Object.hasOwn(examples, id) ? examples[id] : null;
  return row && {...row, board: dofBoard(row.attachment), url: root + row.path};
}
