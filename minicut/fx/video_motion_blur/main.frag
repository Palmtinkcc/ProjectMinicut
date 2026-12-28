//#use sampling
uniform sampler2D u_flow;
uniform float u_s, u_max_v;
uniform int u_n;

void main() {
  vec2 xy = floor(gl_FragCoord.xy);
  vec2 fraw = texture(u_flow, v_uv).rg;
  vec2 fv = (fraw - 0.5) * 2.0 * u_max_v;
  float mag = length(fv) * u_s;
  vec4 orig = fetch_rep(ivec2(xy));
  if (mag < 0.01) {
    o = orig;
    return;
  }
  vec4 acc = vec4(0.0);
  float denom = float(max(1, u_n - 1));
  for (int k = 0; k < u_n; k++) {
    float off = (float(k) / denom - 0.5) * u_s;
    acc += bil_rep(xy + fv * off);
  }
  vec4 blurred = acc / float(u_n);
  float wt = clamp(mag / 0.6, 0.0, 1.0);
  o = mix(orig, blurred, wt);
}
