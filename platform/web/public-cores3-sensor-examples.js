const upstream = 'https://raw.githubusercontent.com/m5stack/uiflow-micropython/a61a29409f09f1f4bebae05e15c4bd6dcc4956b6/examples/';
const rows = {
  'cores3-board-als': {
    name:'CoreS3 ALS', sensor:'als', path:'hardware/als/als_cores3_example.py', bytes:885,
    sha256:'b72ef6848ddd505195e573314502ce10ea69157cb82e12adadf97c69948023e1',
    labels:['较低环境光','较高环境光'],
  },
  'cores3-board-imu': {
    name:'CoreS3 IMU', sensor:'imu', path:'hardware/imu/imu_cores3_example.py', bytes:1859,
    sha256:'8666f25baa5b3e23bed480d5fe3cedfc1ac01b799496b80b31b3345ad948e954',
    labels:['静止采样','运动采样'],
  },
};

export function cores3SensorExample(id) {
  const row = Object.hasOwn(rows,id) ? rows[id] : null;
  return row && {...row,attachment:id,board:'m5stack-cores3',url:upstream+row.path};
}
