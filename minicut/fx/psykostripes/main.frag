//#use blend
uniform float u_rh, u_t, u_wave, u_freq, u_hue, u_op;
uniform vec2 u_dir;
uniform int u_mode;

void main() {
  vec4 base = texture(u_in, v_uv);
  vec2 xy = floor(gl_FragCoord.xy);
  vec2 nxy = (xy - u_size * 0.5) / u_rh;
  float wv = sin(nxy.x * 6.0 + u_t) * 0.15 * u_wave + sin(nxy.y * 9.0 - u_t * 1.3) * 0.1 * u_wave;
  float u = (dot(nxy, u_dir) + wv) * u_freq;
  vec3 col = hsv2bgr(vec3(u * 0.5 + u_t * 0.2 + u_hue, 0.9, 1.0));
  o = blend_fx(base, col, 1.0, u_mode, u_op);
}
