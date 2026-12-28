uniform vec2 u_c; uniform float u_s, u_gh; uniform vec3 u_col;
void main() {
  vec2 xy = floor(gl_FragCoord.xy) * 2.0 + 0.5;
  float d = length(xy - u_c);
  float fl = exp(-d / (u_s * 0.18)) * 1.2 + exp(-pow(d / (u_s * 0.55), 2.0)) * 0.35;
  vec3 out_c = u_col * fl;
  vec2 full_sz = u_size * 2.0;
  vec2 o_ = full_sz * 0.5 - u_c;
  const float pos[5] = float[5](0.5, 1.0, 1.5, 2.1, -0.4);
  const float rad[5] = float[5](0.09, 0.16, 0.07, 0.22, 0.12);
  const float amp[5] = float[5](0.35, 0.28, 0.4, 0.2, 0.25);
  float h = full_sz.y;
  for (int k = 0; k < 5; k++) {
    vec2 g = u_c + o_ * pos[k] * 2.0;
    float dd = length(xy - g);
    float R = rad[k] * h;
    float ring = exp(-pow((dd - R) / (h * 0.012), 2.0)) * 0.6 + smoothstep(0.0, R, R - dd) * 0.25;
    vec3 gc = u_col * 0.6 + vec3(0.5 * float(k & 1), 0.3, 0.5 * float((k + 1) & 1)) * 0.5;
    out_c += gc * (ring * amp[k] * u_gh);
  }
  o = vec4(out_c, 1.0);
}
