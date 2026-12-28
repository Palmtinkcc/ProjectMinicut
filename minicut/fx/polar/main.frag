//#use sampling
uniform int u_to; uniform vec2 u_c;
void main() {
  vec2 xy = floor(gl_FragCoord.xy);
  float half_diag = length(u_in_sz) * 0.5;
  vec2 s;
  if (u_to == 1) {
    vec2 d = xy - u_c;
    float r = length(d);
    float a = (d.x == 0.0 && d.y == 0.0) ? 0.0 : atan(d.y, d.x);
    s.x = fmodp((a / 6.28318530718 + 0.5) * u_in_sz.x, u_in_sz.x);
    s.y = clamp(r / half_diag * u_in_sz.y, 0.0, u_in_sz.y - 1.0);
  } else {
    float ang = xy.x / u_in_sz.x * 6.28318530718 - 3.14159265359;
    float rs = xy.y / u_in_sz.y * half_diag;
    s = u_c + vec2(cos(ang), sin(ang)) * rs;
  }
  o = bil(s);
}
