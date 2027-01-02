package dev.skyforge.ai.forge;

import com.google.gson.JsonArray;
import com.google.gson.JsonObject;
import dev.skyforge.ai.mixin.SuitFields;
import dev.skyforge.suit.DeployStyle;
import dev.skyforge.suit.Suit;
import dev.skyforge.suit.Weapon;
import java.util.ArrayList;
import java.util.List;
import java.util.Locale;
import java.util.Set;
import net.minecraft.world.entity.EquipmentSlot;

/** A suit made during play. The simple 1-10 scales are what the designer writes; apply() turns them into Skyforge's own numbers. */
public final class Blueprint {
   public static final Set<String> PATTERNS = Set.of("plain", "steel", "stripes", "panels", "camo", "circuit", "scales", "fade");
   public final String name;
   public final String story;
   public final Suit base;
   /** Its own body, when it was made from nothing; null when it wears a stock one. */
   public final Shape shape;
   /** Helmet, leggings and boots may come from other suits than the chest. */
   public final Suit head, legs, boots;
   public final int primary, secondary, accent, dark, glow;
   /** What colour each fire is, or -1 for the one it always had. */
   public final int fireOne, fireTwo;
   /** Three spare paints for a body made from nothing. */
   public final int[] more;
   public final String pattern;
   public final int core, space, missiles;
   public final float damage, punch, size, run, jump;
   private final double power, recharge, speed, agility, armour;
   /** Leaves a line of its own colour behind it at speed. */
   public final boolean trail;
   /** What the plain power core in its chest looks like, or null for the crystal. */
   public final CoreSpec reactor;
   /** The colour its jets burn in, or -1 for the usual. */
   public final int flame;
   /** Every plate flies in by itself wherever it is put on, and it lands with a ring. */
   public final boolean flagship;
   /** A nano suit with a painted sheet and raised parts of its own, or empty. */
   public final String art;
   private final boolean homing, lance, warm;
   private final DeployStyle style;
   private final List<Weapon> weapons;

   Blueprint(JsonObject in) {
      Spec s = new Spec(in);
      name = s.title("name", "Unnamed suit", 24);
      story = s.title("story", "", 140);
      shape = s.word("body", "").equals("scratch") ? new Shape(in) : null;
      Suit look = Suit.byId(s.word("body", "vanguard"));
      base = look == null || look == Suit.RIG || Forge.slot(look) >= 0 ? Suit.VANGUARD : look;
      head = part(s, "head", base);
      legs = part(s, "legs", base);
      boots = part(s, "boots", base);
      primary = s.colour("primary", 0x2E6F8E);
      secondary = s.colour("secondary", 0xD9DDE3);
      accent = s.colour("accent", 0xE0A030);
      dark = s.colour("dark", 0x161B24);
      glow = s.colour("glow", 0x7FE8FF);
      fireOne = s.colour("primary_fire_colour", -1);
      fireTwo = s.colour("secondary_fire_colour", -1);
      more = new int[]{s.colour("colour1", primary), s.colour("colour2", secondary), s.colour("colour3", accent)};
      String pat = s.word("pattern", "plain");
      pattern = PATTERNS.contains(pat) ? pat : "plain";
      power = s.number("power", 5, 1, 10);
      recharge = s.number("recharge", 5, 1, 10);
      speed = s.number("speed", 5, 1, 10);
      agility = s.number("agility", 5, 1, 10);
      armour = s.number("armour", 5, 1, 10);
      damage = (float)s.number("damage", 5, 1, 10);
      punch = (float)s.number("punch", 0, 0, 10);
      run = (float)s.number("run", 0, 0, 10);
      jump = (float)s.number("jump", 0, 0, 10);
      size = (float)s.number("size", 1, 0.6, 1.6);
      missiles = (int)s.number("missiles", 0, 0, 16);
      core = (int)s.number("core", 2, 1, 3);
      space = (int)s.number("space", 0, 0, 4);
      homing = s.flag("homing");
      lance = s.flag("lance");
      warm = s.flag("ice_proof");
      trail = s.flag("trail");
      reactor = in.has("reactor") && in.get("reactor").isJsonObject() ? new CoreSpec(in.getAsJsonObject("reactor")) : null;
      flame = in.has("flame") ? s.colour("flame", -1) : -1;
      flagship = s.flag("flagship");
      art = base.nano() && List.of("apogee", "aurelian").contains(s.word("art", "")) ? s.word("art", "") : "";
      DeployStyle st = base.style;
      try {
         st = DeployStyle.valueOf(s.word("arrival", st.name()).toUpperCase(Locale.ROOT));
      } catch (IllegalArgumentException ignored) {
      }
      style = st == DeployStyle.NANO && !base.nano() ? DeployStyle.SEQUENCE : st;
      List<Weapon> w = new ArrayList<>();
      List<String> keys = new ArrayList<>(List.of(s.word("primary_fire", ""), s.word("secondary_fire", "")));
      keys.addAll(s.words("weapons"));                 // the first is the primary fire, the second the secondary
      for (String key : keys) {
         for (Weapon k : Weapon.values()) {
            if (k != Weapon.NONE && !w.contains(k) && key.contains(k.name().toLowerCase(Locale.ROOT))) {
               w.add(k);
            }
         }
      }
      weapons = w.isEmpty() ? List.of(Weapon.PULSE) : List.copyOf(w);
   }

   private static Suit part(Spec s, String key, Suit other) {
      Suit k = Suit.byId(s.word(key + "_from", other.id));
      return k == null || k == Suit.RIG || Forge.slot(k) >= 0 ? other : k;
   }

   /** The stock suit one piece takes its shape from. */
   public Suit from(EquipmentSlot slot) {
      return switch (slot) {
         case HEAD -> head;
         case LEGS -> legs;
         case FEET -> boots;
         default -> base;
      };
   }

   JsonObject write() {
      JsonObject o = new JsonObject();
      o.addProperty("name", name);
      o.addProperty("story", story);
      o.addProperty("body", shape == null ? base.id : "scratch");
      if (shape != null) {
         shape.write(o);
         for (int i = 0; i < 3; i++) {
            o.addProperty("colour" + (i + 1), Spec.hex(more[i]));
         }
      }
      o.addProperty("head_from", head.id);
      o.addProperty("legs_from", legs.id);
      o.addProperty("boots_from", boots.id);
      o.addProperty("primary", Spec.hex(primary));
      o.addProperty("secondary", Spec.hex(secondary));
      o.addProperty("accent", Spec.hex(accent));
      o.addProperty("dark", Spec.hex(dark));
      o.addProperty("glow", Spec.hex(glow));
      if (fireOne >= 0) {
         o.addProperty("primary_fire_colour", Spec.hex(fireOne));
      }
      if (fireTwo >= 0) {
         o.addProperty("secondary_fire_colour", Spec.hex(fireTwo));
      }
      o.addProperty("pattern", pattern);
      o.addProperty("power", power);
      o.addProperty("recharge", recharge);
      o.addProperty("speed", speed);
      o.addProperty("agility", agility);
      o.addProperty("armour", armour);
      o.addProperty("damage", damage);
      o.addProperty("punch", punch);
      o.addProperty("run", run);
      o.addProperty("jump", jump);
      o.addProperty("size", size);
      o.addProperty("missiles", missiles);
      o.addProperty("core", core);
      o.addProperty("space", space);
      o.addProperty("homing", homing);
      o.addProperty("lance", lance);
      o.addProperty("ice_proof", warm);
      o.addProperty("trail", trail);
      if (reactor != null) {
         o.add("reactor", reactor.write());
      }
      if (flame >= 0) {
         o.addProperty("flame", Spec.hex(flame));
      }
      o.addProperty("flagship", flagship);
      o.addProperty("art", art);
      o.addProperty("arrival", style.name().toLowerCase(Locale.ROOT));
      JsonArray a = new JsonArray();
      weapons.forEach(w -> a.add(w.name().toLowerCase(Locale.ROOT)));
      o.add("weapons", a);
      return o;
   }

   /** Weapon damage beside a stock suit's: 5 is the same, 10 nearly double. */
   public float damageScale() {
      return 0.2F + 0.16F * damage;
   }

   void apply(Suit slot) {
      SuitFields f = (SuitFields)(Object)slot;
      f.ai$displayName(name);
      f.ai$capacity((int)(500 + 550 * power));
      f.ai$regen((float)(0.4 + 0.33 * recharge));
      f.ai$cruise((float)(0.35 + 0.11 * speed));
      f.ai$boost((float)(0.5 + 0.3 * speed));
      f.ai$accel((float)(0.05 + 0.012 * agility));
      f.ai$iceAltitude(warm ? -1 : 190);
      f.ai$missiles(missiles);
      f.ai$homing(homing);
      f.ai$lance(lance);
      f.ai$helmet((int)Math.round(1 + armour * 0.4));
      f.ai$chest((int)Math.round(3 + armour));
      f.ai$legs((int)Math.round(2 + armour * 0.8));
      f.ai$boots((int)Math.round(1 + armour * 0.4));
      f.ai$toughness((float)(armour * 0.4));
      f.ai$knockback((float)(armour * 0.02));
      f.ai$durability((int)(15 + armour * 8));
      f.ai$style(style);
      f.ai$weapons(weapons);
   }

   static void blank(Suit slot, int index) {
      new Blueprint(new JsonObject()).apply(slot);
      ((SuitFields)(Object)slot).ai$displayName("Blank Frame " + (index + 1));
   }

   public List<String> facts() {
      List<String> out = new ArrayList<>();
      out.add("Power " + (int)power + "  Recharge " + (int)recharge);
      out.add("Speed " + (int)speed + "  Agility " + (int)agility);
      out.add("Armour " + (int)armour + "  Damage " + (int)damage);
      if (punch > 0 || run > 0 || jump > 0) {
         out.add("Punch " + (int)punch + "  Run " + (int)run + "  Jump " + (int)jump);
      }
      if (missiles > 0) {
         out.add("Missiles " + missiles + (homing ? " (homing)" : ""));
      }
      out.add(String.join(", ", weapons.stream().map(w -> w.label).toList()) + (lance ? ", Core Lance" : ""));
      return out;
   }
}
