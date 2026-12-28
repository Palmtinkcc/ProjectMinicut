//#use sampling
//#use blend
uniform sampler2D u_blur; uniform float u_s, u_sh;
void main() {
  vec2 xy = floor(gl_FragCoord.xy);
  float ph = fmodp(xy.x / u_s, 1.0);
  float nrm = (ph - 0.5) * 2.0;
  vec4 base = texture(u_in, v_uv);
  vec3 bl = texture(u_blur, v_uv).rgb;
  vec4 out_c = blend_fx(base, bl, 1.0, 2, 0.8);
  float sh = pow(clamp(nrm, 0.0, 1.0), 2.0) * u_sh;
  o = vec4(clamp(out_c.rgb + sh, 0.0, 1.0), out_c.a);
}
