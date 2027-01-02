package dev.skyforge.ai.view;

import java.util.ArrayList;
import java.util.List;
import com.mojang.math.Axis;
import dev.skyforge.ai.forge.ForgeClient;
import dev.skyforge.ai.gear.FlightStyle;
import dev.skyforge.ai.gear.FlightStyle.Fly;
import dev.skyforge.ai.gear.FlightStyle.Land;
import dev.skyforge.ai.gear.FlightStyle.Limb;
import dev.skyforge.ai.gear.FlightStyle.Wing;
import dev.skyforge.ai.gear.Stance;
import dev.skyforge.ai.gear.Stance.Shape;
import dev.skyforge.ai.motion.Strider;
import dev.skyforge.ai.motion.Wings;
import dev.skyforge.ai.motion.Flight;
import dev.skyforge.ai.arms.Gun;
import dev.skyforge.ai.arms.Parts;
import dev.skyforge.suit.SuitHelper;
import net.minecraft.client.Minecraft;
import net.minecraft.client.gui.GuiGraphics;
import net.minecraft.client.gui.screens.Screen;
import net.minecraft.client.gui.screens.inventory.InventoryScreen;
import net.minecraft.client.player.LocalPlayer;
import net.minecraft.network.chat.Component;
import net.minecraft.util.Mth;
import org.joml.Quaternionf;
import org.joml.Vector3f;

/** The suit's own menu: how you fly and land, your wings and back arms, and the shape of the suit. Your own suit shows each choice. */
public final class FlightScreen extends Screen {
   private static final int WIDE = 356, TALL = 206, SIDE = 96, ROW = 18;
   /** What the suit goes through to show off a way of flying, and for how many ticks each. */
   private static final String[] SHOW = {"hover", "glide", "cruise", "bank_right", "cruise", "flare"};
   private static final int[] LONG = {34, 30, 46, 34, 24, 28};
   private static final String[] PAGES = {"Flight", "Wings", "Shape", "Blasters", "Shoulder", "Fix", "Parts", "Auto"};
   private static final String[] SHAPES = {"The suit as it is.", "Launchers and hot forearms. Hits harder, thinner armour.", "Fins and drawn-in plates. Flies and runs faster, thinner armour.",
      "Slabs, chest doors and light shields. Much more armour, slower.", "Struts in the ground, two cannons. Hold fire to use them. You can't walk.",
      "Lights out, matt black. Mobs notice you late; sneak and you vanish. Uses energy.", "Coils out, vents open. Everything hits and flies at full power until the core runs low.",
      "Picks for you: armour when you're hurt, launchers in a fight, fins at speed, stealth when you sneak."};
   private static int page;
   private int x, y, fly, land, at, wing, arms, limb, shape;
   private boolean landing, limbs;
   private int gun, form, shoulder;
   private boolean formed;
   private boolean checks;
   private List<Check> found = List.of();

   /** One thing that can stand in the way of flying, and whether it does. */
   private record Check(boolean fine, String what) {
   }
   private final dev.skyforge.ai.motion.GunShow show = new dev.skyforge.ai.motion.GunShow();

   private FlightScreen() {
      super(Component.literal("Suit"));
   }

   public static void open() {
      Minecraft mc = Minecraft.getInstance();
      if (mc.player == null) {
         return;
      }
      if (SuitHelper.active(mc.player) == null) {
         mc.player.displayClientMessage(Component.literal("Put a suit on first, then pick how it flies."), true);
         return;
      }
      mc.setScreen(new FlightScreen());
   }

   @Override
   protected void init() {
      x = (width - WIDE) / 2;
      y = (height - TALL) / 2;
      LocalPlayer p = minecraft.player;
      fly = FlightStyle.fly(p).ordinal();
      land = FlightStyle.land(p).ordinal();
      wing = FlightStyle.wing(p).ordinal();
      arms = FlightStyle.arms(p);
      limb = FlightStyle.limb(p).ordinal();
      shape = Stance.adapts(p) ? Shape.values().length : Stance.shape(p).ordinal();
      gun = dev.skyforge.ai.arms.Guns.base(p).ordinal();
      formed = dev.skyforge.ai.arms.Guns.of(p).form();
      form = dev.skyforge.ai.arms.Guns.into(p).ordinal();
      shoulder = dev.skyforge.ai.arms.Guns.shoulder(p);
      made = dev.skyforge.ai.arms.Guns.parts(p);
      build();
   }

   /** Weapons grow only out of a nano suit, so only there have they a page. */
   private boolean has(int page) {
      return page != 3 && page != 4 && page != 6 || SuitHelper.active(minecraft.player) instanceof dev.skyforge.suit.Suit s && s.nano();
   }

   /** The workshop sits beside the weapons it is for. */
   private static final int[] ORDER = {0, 1, 2, 3, 6, 4, 7, 5};
   private static Parts.Slot slot = Parts.Slot.BARREL;
   private int made;

   /** What the workshop is working on. */
   private Gun working() {
      return Gun.values()[formed ? form : gun];
   }

   private void build() {
      clearWidgets();
      if (!has(page)) {
         page = 0;
      }
      int right = x + WIDE - 8 - SIDE;
      for (int i = 0, at = x + WIDE - 6; i < PAGES.length; i++) {
         int n = ORDER[PAGES.length - 1 - i], w = font.width(PAGES[n]) + (has(3) ? 6 : 9);
         if (!has(n)) {
            continue;
         }
         at -= w + 2;
         addRenderableWidget(Sleek.of(PAGES[n], at, y + 3, w, 13, b -> {
            page = n;
            build();
         }).on(() -> page == n));
      }
      if (page == 0) {
         for (Fly f : Fly.values()) {
            row(f.label, x + 8, f.ordinal(), () -> fly == f.ordinal(), () -> {
               fly = f.ordinal();
               show(false);
               send("fly:" + fly);
            });
         }
         for (Land l : Land.values()) {
            row(l.label, right, l.ordinal(), () -> land == l.ordinal(), () -> {
               land = l.ordinal();
               show(true);
               send("land:" + land);
            });
         }
      } else if (page == 1) {
         for (Wing w : Wing.values()) {
            row(w.label, x + 8, w.ordinal(), () -> wing == w.ordinal(), () -> {
               wing = w.ordinal();
               limbs = false;
               at = 0;
               send("wing:" + wing);
            });
         }
         for (int i = 0; i < 4; i++) {
            int n = 2 + i * 2;
            addRenderableWidget(Sleek.of("" + n, right + i * 25, y + 32, 21, 16, b -> {
               arms = n;
               limbs = true;
               send("arms:" + n);
            }).on(() -> arms == n));
         }
         for (Limb l : Limb.values()) {
            row(l.label, right, l.ordinal() + 2, () -> limb == l.ordinal(), () -> {
               limb = l.ordinal();
               limbs = true;
               send("limb:" + limb);
            });
         }
         addRenderableWidget(Sleek.of("", right, y + 32 + 6 * ROW + 4, SIDE, 16, b -> send("reach:0")));
      } else if (page == 3) {
         for (var k : dev.skyforge.ai.arms.Gun.values()) {
            if (k.form()) {
               row(k.label, right, k.ordinal() - dev.skyforge.ai.arms.Gun.OWN, () -> formed && form == k.ordinal(), () -> {
                  formed = !formed || form != k.ordinal();                 // the one it already is: back to the blaster
                  form = k.ordinal();
                  show.restart();
                  send(formed ? "gun:" + form : "turn:-1");
               });
            } else {
               row(k.label, x + 8, k.ordinal(), () -> gun == k.ordinal(), () -> {
                  gun = k.ordinal();
                  formed = false;
                  show.restart();
                  send("gun:" + gun);
               });
            }
         }
      } else if (page == 6) {
         for (Parts.Slot k : Parts.Slot.values()) {
            row(k.label, x + 8, k.ordinal(), () -> slot == k, () -> {
               slot = k;
               build();
            });
         }
         for (Parts k : slot.all()) {
            row(k.label, right, k.index(), () -> Parts.in(made, slot) == k, () -> {
               made = k.into(made);
               send("part:" + (k.slot.ordinal() * 8 + k.index()));
            });
         }
         for (var w : children()) {                                         // what this weapon can't carry can't be picked
            if (w instanceof Sleek b && b.getX() == right) {
               for (Parts k : slot.all()) {
                  if (b.getY() == y + 32 + k.index() * ROW) {
                     b.active = k.fits(working());
                  }
               }
            }
         }
         addRenderableWidget(Sleek.of("All standard", x + 8, y + 32 + 7 * ROW, SIDE, 16, b -> {
            made = 0;
            show.restart();
            for (Parts.Slot k : Parts.Slot.values()) {
               send("part:" + k.ordinal() * 8);
            }
         }).left());
      } else if (page == 4) {
         for (var k : dev.skyforge.ai.arms.Shoulder.Kind.values()) {
            row(k.label, x + 8, k.ordinal(), () -> shoulder == k.ordinal(), () -> {
               shoulder = k.ordinal();
               send("shoulder:" + shoulder);
            });
         }
      } else if (page == 7) {
         LocalPlayer me = minecraft.player;
         boolean nano = SuitHelper.active(me).nano(), fitted = dev.skyforge.ai.gear.Gear.has(me, nano ? "autopilot_module" : "remote_module");
         swap("Save me", 0, "guardian", FlightStyle.GUARDIAN, true);
         if (nano) {
            swap("Attack mobs", 1, "attack", FlightStyle.ATTACK, fitted);
            swap("Build houses", 2, "build", FlightStyle.BUILD, fitted);
            Sleek go = Sleek.of("Autopilot", x + 8, y + 32 + 4 * ROW, SIDE, 16, b -> {
               dev.skyforge.ai.NanoPilot.flip(me);
               if (dev.skyforge.ai.NanoPilot.on()) {
                  onClose();
               }
            }).left().on(dev.skyforge.ai.NanoPilot::on);
            go.active = fitted;
            addRenderableWidget(go);
         }
      } else if (page == 5) {
         java.util.function.DoubleFunction<String> deg = v -> Math.round(v) == 0 ? "usual" : Math.round(v) + "\u00b0", pct = v -> Math.round(v * 100) + "%", high = v -> Math.abs(v) < 0.05 ? "usual" : String.format(java.util.Locale.ROOT, "%+.1f", v);
         Object[][] all = {{"Legs apart", Look.LEGS, -10.0, 20.0, deg}, {"Arms out", Look.ARMS, -20.0, 40.0, deg}, {"Lean", Look.TILT, 0.0, 1.3, pct},
            {"Turns", Look.BANK, 0.0, 2.0, pct}, {"Flames", Look.FIRE, 0.2, 2.0, pct}, {"Quickness", Look.SOFT, 0.4, 2.0, pct}};
         int at = y + 32;
         for (Object[] o : all) {
            @SuppressWarnings("unchecked")
            var say = (java.util.function.DoubleFunction<String>)o[4];
            addRenderableWidget(new Slide((String)o[0], x + 8, at, SIDE, (net.neoforged.neoforge.common.ModConfigSpec.DoubleValue)o[1], (Double)o[2], (Double)o[3], say));
            at += ROW;
         }
         Object[][] leg = {{"R leg swing", Look.RIGHT_SWING, 45.0, deg}, {"L leg swing", Look.LEFT_SWING, 45.0, deg}, {"R leg height", Look.RIGHT_UP, 4.0, high}, {"L leg height", Look.LEFT_UP, 4.0, high}};
         for (int i = 0; i < leg.length; i++) {
            @SuppressWarnings("unchecked")
            var say = (java.util.function.DoubleFunction<String>)leg[i][3];
            double most = (Double)leg[i][2];
            addRenderableWidget(new Slide((String)leg[i][0], right, y + 32 + (i + 3) * ROW, SIDE, (net.neoforged.neoforge.common.ModConfigSpec.DoubleValue)leg[i][1], -most, most, say));
         }
         addRenderableWidget(Sleek.of("Animation", x + 8, at + 4, SIDE, 16, b -> {
            Look.MOVES.set(!Look.MOVES.get());
            Look.MOVES.save();
         }).left().on(Look.MOVES::get));
         addRenderableWidget(Sleek.of("What's wrong?", right, y + 32, SIDE, 16, b -> {
            checks = !checks;
            found = look(minecraft);
         }).left().on(() -> checks));
         addRenderableWidget(Sleek.of("Reset flight", right, y + 32 + ROW, SIDE, 16, b -> {
            send("reset:0");
            dev.skyforge.ai.motion.Motion.of(minecraft.player).flight.forget();
            minecraft.player.setNoGravity(false);
            minecraft.player.displayClientMessage(Component.literal("Flight reset. Double-tap jump to take off"), true);
         }).left());
         addRenderableWidget(Sleek.of("Usual settings", right, y + 32 + 2 * ROW, SIDE, 16, b -> {
            for (Object[] o : all) {
               var v = (net.neoforged.neoforge.common.ModConfigSpec.DoubleValue)o[1];
               v.set(v.getDefault());
            }
            for (Object[] o : leg) {
               ((net.neoforged.neoforge.common.ModConfigSpec.DoubleValue)o[1]).set(0.0);
            }
            Look.MOVES.set(true);
            Look.SPEC.save();
            build();
         }).left());
      } else {
         for (int i = 0; i <= Shape.values().length; i++) {
            int n = i;
            row(n == Shape.values().length ? "Adaptive" : Shape.values()[n].label, x + 8, n, () -> shape == n, () -> {
               shape = n;
               send("shape:" + n);
            });
         }
      }
      addRenderableWidget(Sleek.of("Done", right, y + TALL - 23, SIDE, 16, b -> onClose()).strong());
      show(false);
   }

   /** A switch the server keeps. */
   private void swap(String label, int n, String name, int bit, boolean can) {
      boolean[] now = {FlightStyle.on(minecraft.player, bit)};
      Sleek b = Sleek.of(label, x + 8, y + 32 + n * ROW, SIDE, 16, k -> {
         now[0] = !now[0];
         send(name + ":" + (now[0] ? 1 : 0));
      }).left().on(() -> now[0]);
      b.active = can;
      addRenderableWidget(b);
   }

   private void row(String label, int x, int n, java.util.function.BooleanSupplier on, Runnable pick) {
      addRenderableWidget(Sleek.of(label, x, y + 32 + n * ROW, SIDE, 16, b -> pick.run()).left().on(on));
   }

   /** Everything that can keep a suit on the ground or pull at its flight, looked at right now. */
   private static List<Check> look(Minecraft mc) {
      LocalPlayer p = mc.player;
      List<Check> out = new ArrayList<>();
      var st = dev.skyforge.client.ClientState.status;
      boolean can = SuitHelper.canFly(p), power = st.energy() >= 20, other = p.getAbilities().flying || p.isFallFlying();
      out.add(new Check(can, can ? "Suit is able to fly" : SuitHelper.powered(p) ? "No boots: put the whole suit on" : "No core in the suit"));
      out.add(new Check(power, power ? "Enough power" : "Not enough power. Let it charge on the ground"));
      if (st.iced()) {
         out.add(new Check(false, "Thrusters are iced over. Go lower"));
      }
      if (st.overheated()) {
         out.add(new Check(false, "Too hot for top speed. Slow down a little"));
      }
      if (p.isPassenger()) {
         out.add(new Check(false, "You're riding something"));
      }
      out.add(new Check(!other, other ? p.isFallFlying() ? "An elytra is flying you" : "Creative mode or another mod is flying you, so the suit keeps out of it" : "No other flight in the way"));
      if (!Look.moves()) {
         out.add(new Check(false, "Flight animation is switched off"));
      }
      int shared = 0;
      for (var k : mc.options.keyMappings) {
         String id = k.getName();
         if (k.isUnbound() || !(id.equals("key.skyforge.flight") || id.equals("key.skyforge.take_off") || id.equals("key.skyforge.form"))) {
            continue;
         }
         for (var o : mc.options.keyMappings) {
            if (o != k && !o.isUnbound() && o.getKey().equals(k.getKey()) && o.getKeyModifier() == k.getKeyModifier() && shared++ < 2) {
               out.add(new Check(false, k.getTranslatedKeyMessage().getString() + " is also \"" + Component.translatable(o.getName()).getString() + "\""));
            }
         }
      }
      if (shared == 0) {
         out.add(new Check(true, "No key is used twice"));
      }
      return out;
   }

   private void show(boolean landing) {
      this.landing = landing;
      at = 0;
   }

   private static void send(String what) {
      if (ForgeClient.ready()) {
         ForgeClient.ask(what.startsWith("shape") || what.startsWith("reach") ? 0 : -1, "style", what);
      }
   }

   @Override
   public void tick() {
      LocalPlayer p = minecraft.player;
      if (p == null || SuitHelper.active(p) == null || !p.isAlive()) {
         onClose();
         return;
      }
      Strider.shown = page == 1 && limbs;
      Wings.shown = page == 1 && !limbs ? "hover" : null;
      if (page == 1) {
         for (var w : children()) {
            if (w instanceof Sleek b && b.getY() == y + 32 + 6 * ROW + 4) {
               b.setMessage(Component.literal(Stance.arms(p) ? "Fold arms away" : "Bring arms out"));
            }
         }
      } else if (page == 2 && at > 12) {               // the suit has the last word: siege in the air, an empty core
         shape = Stance.adapts(p) ? Shape.values().length : Stance.shape(p).ordinal();
      }
      if (page == 3 || page == 6) {
         show.made(made);
         show.from = dev.skyforge.ai.arms.Gun.values()[gun];
         show.tick(dev.skyforge.ai.arms.Gun.values()[formed ? form : gun]);
      }
      dev.skyforge.ai.motion.ShoulderLook.shown = page == 4;
      if (page == 5 && checks && at % 10 == 0) {
         found = look(minecraft);
      }
      if (page >= 2 && page != 5 || page == 1 && limbs) {
         Flight.show("stand", 0, 0);
      } else if (landing) {
         Land l = Land.values()[land] == Land.AUTO ? at / 70 % 2 == 0 ? Land.STEP : Land.POINT : Land.values()[land];
         int k = at % 70 - 18;
         if (k < 0) {
            Flight.show("approach", at % 70, fly);
         } else if (k < l.ticks) {
            Flight.show(l.clip, k, fly);
         } else {
            Flight.show("stand", 0, fly);
         }
      } else {
         int all = 0, k;
         for (int n : LONG) {
            all += n;
         }
         k = at % all;
         for (int i = 0; i < SHOW.length; i++) {
            if (k < LONG[i]) {
               Flight.show(SHOW[i], SHOW[i].equals("flare") ? k : at, fly);
               if (page == 1) {
                  Wings.shown = SHOW[i].equals("cruise") || SHOW[i].startsWith("bank") ? "cruise" : "hover";
               }
               break;
            }
            k -= LONG[i];
         }
      }
      at++;
   }

   @Override
   public void removed() {
      Flight.show(null, 0, 0);
      Wings.shown = null;
      Strider.shown = false;
      dev.skyforge.ai.motion.ShoulderLook.shown = false;
   }

   @Override
   public void renderBackground(GuiGraphics g, int mx, int my, float partial) {
      LocalPlayer p = minecraft.player;
      int tint = Sleek.tint = 0xFF000000 | dev.skyforge.client.SuitRender.glowColor(SuitHelper.active(p) == null ? dev.skyforge.suit.Suit.VANGUARD : SuitHelper.active(p));
      Sleek.panel(g, x, y, WIDE, TALL, tint);
      g.drawString(font, "SUIT", x + 6, y + 6, tint, false);
      int right = x + WIDE - 7 - SIDE, soft = 0xFFB8D8E6;
      g.drawString(font, page == 0 ? "How you fly" : page == 1 ? "Wings" : page == 2 ? "Shape" : page == 3 ? "Blaster" : page == 4 ? "On your shoulder" : page == 6 ? working().label : page == 7 ? "By itself" : "How it looks to you", x + 9, y + 21, soft, false);
      g.drawString(font, page == 0 ? "How you land" : page == 1 ? "Back arms" : page == 2 || page == 4 || page == 7 ? "What it does" : page == 3 ? "Turns into" : page == 6 ? slot.label : "Help", right, y + 21, soft, false);
      if (page == 1) {
         g.drawString(font, "What they do", right, y + 55, soft, false);
      } else if (page == 2 || page == 4) {
         int line = y + 34;
         for (var part : font.split(Component.literal(page == 2 ? SHAPES[shape] : dev.skyforge.ai.arms.Shoulder.Kind.values()[shoulder].about), SIDE)) {
            g.drawString(font, part, right, line, 0xFFC4D3DF, false);
            line += 11;
         }
      }
      if (page == 7) {
         boolean nano = SuitHelper.active(p) != null && SuitHelper.active(p).nano(), fitted = dev.skyforge.ai.gear.Gear.has(p, nano ? "autopilot_module" : "remote_module");
         int line = y + 34;
         for (String say : new String[]{"Save me: no suit on and you fall, or drop below half health? It comes to you.", nano ? fitted ? "Autopilot: the suit plays by itself. Pick what it may do." : "Autopilot needs an Autopilot Module in this suit."
            : fitted ? "Remote: hold R to step out, then sneak + X to fly it from there." : "Remote control needs a Remote Module in this suit."}) {
            for (var part : font.split(Component.literal(say), SIDE)) {
               g.drawString(font, part, right, line, say.contains("needs") ? 0xFFFFB060 : 0xFFC4D3DF, false);
               line += 10;
            }
            line += 6;
         }
      }
      int l = x + SIDE + 14, r = x + WIDE - SIDE - 14, t = y + 20, b = y + TALL - 28;
      g.fillGradient(l, t, r, b, 0x08FFFFFF, Ink.fade(tint, 0.16F));
      g.fill(l, b - 1, r, b, Ink.fade(tint, 0.6F));
      if (page < 2) {
         g.drawString(font, page == 1 ? limbs ? Limb.values()[limb].about : Wing.values()[wing].about : landing ? Land.values()[land].about : Fly.values()[fly].about, x + 9, y + TALL - 18, 0xFFC4D3DF, false);
      }
      g.enableScissor(l, t, r, b);
      if (page == 5 && checks) {
         int line = t + 7;
         for (Check k : found) {
            int c = k.fine ? 0xFF7CE0A0 : 0xFFFFB060;
            g.fill(l + 6, line + 2, l + 9, line + 5, c);
            for (var part : font.split(Component.literal(k.what), r - l - 20)) {
               g.drawString(font, part, l + 14, line, k.fine ? 0xFFC4D3DF : c, false);
               line += 10;
            }
            line += 4;
         }
      } else if (page != 3 && page != 6 || gun == 0 && !formed) {
         body(g, p, (l + r) / 2, (t + b) / 2 + (page == 3 ? 10 : 0), page == 0 || page == 5 ? 57 : page == 3 || page == 6 ? 50 : 46);
      } else {
         show.draw(g, p, (l + r) / 2F - (page != 6 ? 6 : formed && Gun.values()[form].edged() ? 12 : 20), (t + b) / 2F + (page == 6 ? 4 : 16), (page == 6 ? 0.84F : 1) * (!formed ? 112 : Gun.values()[form].edged() ? 72 : Gun.values()[form] == Gun.BOW ? 92 : 112), partial);
         g.drawString(font, page == 6 ? "" : show.doing(), l + 5, b - 12, Ink.fade(tint, 0.9F), false);
      }
      g.disableScissor();
      if (page == 6) {
         Parts at = Parts.in(made, slot);
         String say = working() == Gun.PALM ? "The palm is the suit's own. Pick a blaster first, then build it here." : !at.fits(working()) ? at.label + " waits: it doesn't go on this weapon." : at.about;
         g.drawWordWrap(font, Component.literal(say), l + 6, t + 6, r - l - 12, at.fits(working()) && working() != Gun.PALM ? 0xFFC4D3DF : 0xFFFFB060);
         if (working() != Gun.PALM) {
            bars(g, new Parts.Build(working(), made), l + 6, b - 51, r - l - 12, tint);
         }
      }
      if (page == 3) {
         g.drawWordWrap(font, Component.literal(dev.skyforge.ai.arms.Gun.values()[formed ? form : gun].about), l + 6, t + 6, r - l - 12, 0xFFC4D3DF);
      }
   }

   /** How the parts change it. The mark in the middle of each bar is the weapon as it comes; longer is always better. */
   private void bars(GuiGraphics g, Parts.Build b, int x, int y, int w, int tint) {
      boolean edge = b.gun().edged();
      String[] name = {"Strength", "Reach", "Charging", "Cooling", "Economy"};
      float[] k = {b.hurt(), b.reach(), b.gun().steady() ? 1 : b.fill() / b.wait_(), 1 / b.heat(), 1 / b.cost()};
      for (int i = 0; i < 5; i++) {
         if (edge && i > 0 && i < 4) {
            continue;
         }
         int at = y + (edge ? i == 0 ? 3 : 4 : i) * 10, from = x + 46, wide = w - 46;
         bar[i] += (Mth.clamp(0.5F + (k[i] - 1) * 0.55F, 0.06F, 1) - bar[i]) * 0.2F;      // they slide to where they belong
         g.drawString(font, name[i], x, at, 0xFFB8D8E6, false);
         g.fill(from, at + 2, from + wide, at + 6, 0x30FFFFFF);
         int mid = from + wide / 2, to = from + Math.round(wide * bar[i]);
         g.fill(from, at + 2, Math.min(mid, to), at + 6, Ink.fade(tint, 0.75F));
         if (to > mid) {
            g.fill(mid, at + 2, to, at + 6, 0xFF7CE0A0);
         } else if (to < mid) {
            g.fill(to, at + 2, mid, at + 6, 0x90FF9050);
         }
         g.fill(mid, at + 1, mid + 1, at + 7, 0xFFFFFFFF);
      }
   }

   private final float[] bar = {0.5F, 0.5F, 0.5F, 0.5F, 0.5F};

   /** Your own body from the side, turned a little back and forth so every angle comes by. */
   private static void body(GuiGraphics g, LocalPlayer p, int cx, int cy, int size) {
      float body = p.yBodyRot, bodyOld = p.yBodyRotO, yaw = p.getYRot(), yawOld = p.yRotO, pitch = p.getXRot(), pitchOld = p.xRotO, head = p.yHeadRot, headOld = p.yHeadRotO;
      p.yBodyRot = p.yBodyRotO = p.yHeadRot = p.yHeadRotO = 180;
      p.setYRot(180);
      p.setXRot(0);
      p.yRotO = 180;
      p.xRotO = 0;
      float turn = (page == 0 || page == 5 ? 62 : 150) + (page == 0 || page == 5 ? 34 : 75) * Mth.sin((System.currentTimeMillis() % 9000) / 9000F * Mth.TWO_PI);
      Quaternionf stand = Axis.ZP.rotationDegrees(180).mul(Axis.XP.rotationDegrees(-8)).mul(Axis.YP.rotationDegrees(turn));
      try {
         InventoryScreen.renderEntityInInventory(g, cx, cy, size, new Vector3f(0, p.getBbHeight() / 2, 0), stand, null, p);
      } finally {
         p.yBodyRot = body;
         p.yBodyRotO = bodyOld;
         p.setYRot(yaw);
         p.yRotO = yawOld;
         p.setXRot(pitch);
         p.xRotO = pitchOld;
         p.yHeadRot = head;
         p.yHeadRotO = headOld;
      }
   }

   @Override
   public boolean isPauseScreen() {
      return false;
   }
}
