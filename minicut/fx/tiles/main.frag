//#use sampling
uniform int u_hex; uniform float u_s, u_gap;
void main() {
  vec2 xy = floor(gl_FragCoord.xy);
  float cx, cy, d;
  if (u_hex == 0) {
    cx = (floor(xy.x / u_s) + 0.5) * u_s;
    cy = (floor(xy.y / u_s) + 0.5) * u_s;
    d = max(abs(xy.x - cx), abs(xy.y - cy)) * 2.0 / u_s;
  } else {
    float hs = u_s * 0.58;
    float X = (0.577350269 * xy.x - (1.0 / 3.0) * xy.y) / hs;
    float Z = ((2.0 / 3.0) * xy.y) / hs;
    float Y = -X - Z;
    float rx = roundEven(X), ry = roundEven(Y), rz = roundEven(Z);
    float dxx = abs(rx - X), dyy = abs(ry - Y), dzz = abs(rz - Z);
    if (dxx > dyy && dxx > dzz) rx = -ry - rz;
    else if (dyy <= dzz) rz = -rx - ry;
    cx = hs * 1.732050808 * (rx + rz * 0.5);
    cy = hs * 1.5 * rz;
    d = length(xy - vec2(cx, cy)) / (hs * 0.9);
  }
  vec4 out_c = bil_rep(clamp(vec2(cx, cy), vec2(0.0), u_in_sz - 1.0));
  if (u_gap > 0.0) {
    float edge = smoothstep(1.0 - u_gap * 0.4, 1.0, d);
    out_c.rgb *= (1.0 - edge * 0.8);
  }
  o = out_c;
}
