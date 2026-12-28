//#use noise
//#use blend
uniform float u_s, u_op; uniform int u_mono, u_mode, u_seed;
void main() {
  vec4 base = texture(u_in, v_uv);
  ivec2 cell = ivec2(floor(floor(gl_FragCoord.xy) / u_s));
  uint sd = uint(u_seed);
  vec3 nz = u_mono == 1
    ? vec3(n_rnd(cell, sd))
    : vec3(n_rnd(cell, sd), n_rnd(cell, sd + 1u), n_rnd(cell, sd + 2u));
  o = blend_fx(base, nz, 1.0, u_mode, u_op);
}
