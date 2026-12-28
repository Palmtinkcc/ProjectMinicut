//#use sampling
uniform vec2 u_d; uniform int u_n; uniform float u_bias;
void main() {
  vec2 xy = floor(gl_FragCoord.xy);
  vec4 acc = vec4(0.0);
  float denom = float(max(u_n - 1, 1));
  for (int i = 0; i < u_n; i++) {
    float t = float(i) / denom - u_bias;
    acc += bil_rep(xy - u_d * t);
  }
  o = acc / float(u_n);
}
