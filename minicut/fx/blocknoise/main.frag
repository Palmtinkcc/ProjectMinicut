//#use noise
//#use blend
uniform float u_s, u_contrast, u_op;
uniform int u_mode, u_seed;
uniform vec3 u_c1, u_c2;

void main() {
  vec4 base = texture(u_in, v_uv);
  vec2 xy = floor(gl_FragCoord.xy);
  ivec2 cell = ivec2(floor(xy / u_s));
  float n = n_rnd(cell, uint(u_seed));
  n = clamp((n - 0.5) * u_contrast + 0.5, 0.0, 1.0);
  vec3 col = mix(u_c1, u_c2, n);
  o = blend_fx(base, col, 1.0, u_mode, u_op);
}
