//#use sampling
uniform float u_amp, u_k, u_t2;
void main() {
  vec2 xy = floor(gl_FragCoord.xy);
  float a = texelFetch(u_in, ivec2(xy), 0).a;
  float r = bil(xy + vec2(sin(xy.y * u_k + u_t2) * u_amp, sin(xy.x * u_k + u_t2) * u_amp * 0.5)).b;
  float g = bil(xy + vec2(sin(xy.y * u_k + u_t2 + 5.0) * u_amp, sin(xy.x * u_k + u_t2 + 3.5) * u_amp * 0.5)).g;
  float b = bil(xy + vec2(sin(xy.y * u_k + u_t2 + 11.0) * u_amp, sin(xy.x * u_k + u_t2 + 7.7) * u_amp * 0.5)).r;
  o = vec4(b, g, r, a);
}
