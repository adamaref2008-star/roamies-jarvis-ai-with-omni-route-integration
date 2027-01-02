package dev.skyforge.ai;

import com.mojang.blaze3d.platform.InputConstants;
import dev.skyforge.client.ClientState;
import dev.skyforge.client.FlightController;
import dev.skyforge.net.Action;
import dev.skyforge.net.StatusPayload;
import dev.skyforge.ai.arms.Gun;
import dev.skyforge.ai.arms.Guns;
import dev.skyforge.suit.Suit;
import dev.skyforge.suit.SuitHelper;
import dev.skyforge.suit.Weapon;
import java.util.Comparator;
import java.util.HashMap;
import java.util.Map;
import net.minecraft.client.KeyMapping;
import net.minecraft.client.Minecraft;
import net.minecraft.client.player.Input;
import net.minecraft.client.player.LocalPlayer;
import net.minecraft.core.component.DataComponents;
import net.minecraft.util.Mth;
import net.minecraft.world.InteractionHand;
import net.minecraft.world.entity.LivingEntity;
import net.minecraft.world.entity.Mob;
import net.minecraft.world.entity.NeutralMob;
import net.minecraft.world.entity.item.ItemEntity;
import net.minecraft.world.entity.monster.Creeper;
import net.minecraft.world.entity.monster.EnderMan;
import net.minecraft.world.entity.monster.Enemy;
import net.minecraft.world.entity.monster.warden.Warden;
import net.minecraft.world.level.levelgen.Heightmap;
import net.minecraft.world.phys.Vec3;
import net.neoforged.bus.api.IEventBus;
import net.neoforged.neoforge.client.event.RegisterKeyMappingsEvent;
import net.neoforged.neoforge.client.settings.KeyConflictContext;

/**
 * The nano suit playing by itself: hunts hostile mobs, keeps its distance, eats, picks up what they drop and patrols
 * round where it was switched on. It uses the player's own controls, so it can do nothing a player can't.
 */
public final class NanoPilot {
   private static final KeyMapping KEY = new KeyMapping("key.skyforge.nano_pilot", KeyConflictContext.IN_GAME, InputConstants.Type.KEYSYM, 59, "key.categories.skyforge");
   private static final double SEE = 40, HOME = 40;
   private static boolean on, firing, resting;
   private static String doing = "";
   private static Vec3 home = Vec3.ZERO, spot;
   private static LivingEntity target;
   private static int clock, held, pause, side = 1, sideFor, blind, rocket, shape, chase, eating, slot = -1, kills, jump;
   private static ItemEntity prize;
   private static boolean job, focus, muted;        // a house to build; and the game's own pause when it loses the screen
   private static Vec3 stand = Vec3.ZERO, work = Vec3.ZERO;
   private static String task = "";
   private static final Map<Integer, Integer> SKIP = new HashMap<>();

   private NanoPilot() {
   }

   static void start(IEventBus bus) {
      bus.addListener((RegisterKeyMappingsEvent e) -> e.register(KEY));
   }

   public static boolean on() {
      return on;
   }

   /** The spot it is building at right now, for the pose and the beam; null when it is doing anything else. */
   public static Vec3 working(LocalPlayer p) {
      return on && job && Math.hypot(stand.x - p.getX(), stand.z - p.getZ()) <= 5 ? work : null;
   }

   public static String doing() {
      return doing;
   }

   static void keys(LocalPlayer p) {
      while (KEY.consumeClick()) {
         if (on) {
            Link.show(off(p));
         } else {
            Link.show(begin(p));
         }
      }
   }

   /** From the Suit menu: on or off. */
   public static void flip(LocalPlayer p) {
      Link.show(on ? off(p) : begin(p));
   }

   static String begin(LocalPlayer p) {
      Suit suit = SuitHelper.active(p);
      boolean afar = dev.skyforge.ai.heart.RemoteState.on();
      if (suit == null || !suit.nano() && !afar) {
         return "A nano suit can fight by itself while you wear it. A normal suit can when you fly it from afar.";
      }
      if (!SuitHelper.powered(p) || !SuitHelper.fullSet(p, suit)) {
         return "I need the whole suit on, with a working core.";
      }
      if (!afar && !dev.skyforge.ai.gear.Gear.has(p, "autopilot_module")) {
         return "This suit has no Autopilot Module. Craft one and use it while wearing the suit.";
      }
      Autopilot.stop();
      on = true;
      var options = Minecraft.getInstance().options;
      if (!muted) {                                // or it would stop as soon as they look at another window
         muted = true;
         focus = options.pauseOnLostFocus;
         options.pauseOnLostFocus = false;
      }
      home = p.position();
      spot = null;
      target = null;
      prize = null;
      resting = false;
      kills = clock = blind = eating = held = pause = 0;
      slot = -1;
      SKIP.clear();
      doing = "looking round";
      return attacks(p) ? "I have the suit. I'll hunt round here; any movement key gives it back to you."
         : "I have the suit. Attacking is off, so I'll only patrol and pick things up. Any movement key gives it back to you.";
   }

   private static boolean attacks(LocalPlayer p) {
      return dev.skyforge.ai.heart.RemoteState.on() || dev.skyforge.ai.gear.FlightStyle.on(p, dev.skyforge.ai.gear.FlightStyle.ATTACK);
   }

   static String off(LocalPlayer p) {
      if (!stop()) {
         return "The autopilot is already off.";
      }
      return "Autopilot off. " + (kills == 0 ? "Nothing needed fighting." : kills == 1 ? "One hostile down." : kills + " hostiles down.");
   }

   static boolean stop() {
      boolean was = on;
      on = false;
      if (muted) {
         muted = false;
         Minecraft.getInstance().options.pauseOnLostFocus = focus;
      }
      if (job) {
         job = false;
         if (Minecraft.getInstance().getConnection() != null) {
            dev.skyforge.ai.forge.ForgeClient.ask(-1, "house", "pause");
         }
      }
      LocalPlayer p = Minecraft.getInstance().player;
      if (was && p != null) {
         trigger(false);
         eat(p, false);
      }
      return was;
   }

   /** Stops without a word, when something else says what happens next. */
   public static void hush() {
      stop();
   }

   private static void trigger(boolean down) {
      if (down != firing) {
         firing = down;
         FlightController.send(down ? Action.FIRE_PRESS : Action.FIRE_RELEASE);
         held = 0;
      }
   }

   static void steer(LocalPlayer p, Input in) {
      if (in.forwardImpulse != 0 || in.leftImpulse != 0 || in.jumping || in.shiftKeyDown) {
         String said = off(p);
         Link.show("You have the controls. " + said);
         Link.send("auto", "The pilot took back control. " + said);
         return;
      }
      Suit suit = SuitHelper.active(p);
      boolean afar = dev.skyforge.ai.heart.RemoteState.on();
      if (suit == null || !suit.nano() && !afar || !SuitHelper.powered(p) || !p.isAlive()) {
         stop();
         Link.send("failed", "The suit is off, so its autopilot stopped.");
         return;
      }
      if (!afar && !dev.skyforge.ai.gear.Gear.has(p, "autopilot_module")) {
         stop();
         Link.show("The Autopilot Module is out. You have the controls.");
         Link.send("failed", "The autopilot module was taken out, so the autopilot stopped.");
         return;
      }
      if (job && !dev.skyforge.ai.gear.FlightStyle.on(p, dev.skyforge.ai.gear.FlightStyle.BUILD)) {
         job = false;
         dev.skyforge.ai.forge.ForgeClient.ask(-1, "house", "pause");
      }
      if (target != null && !attacks(p)) {
         target = null;
         trigger(false);
      }
      clock++;
      StatusPayload s = ClientState.status;
      float power = s.energy() / Math.max(1, s.capacity());
      boolean flying = FlightController.flying(p), open = roomAbove(p);
      if (target != null && (!target.isAlive() || target.isRemoved())) {
         if (target.isDeadOrDying()) {
            kills++;
         }
         target = null;
         trigger(false);
      }
      if (target != null && gone(target)) {        // fell off something, or ran: not worth leaving for
         target = null;
         trigger(false);
      }
      if (clock % 8 == 1 && attacks(p)) {
         look(p);
      }
      // hurt or empty: get out of reach until that has passed
      if (!resting && (p.getHealth() <= 7 || power < 0.12F)) {
         resting = true;
         trigger(false);
         String why = p.getHealth() <= 7 ? "We're hurt. Pulling back until you've healed." : "Power is low. I'm resting the core.";
         Link.show(why);
         Link.send("alert", why);
      } else if (resting && p.getHealth() > 14 && power > 0.45F) {
         resting = false;
      }
      boolean hungry = p.getFoodData().getFoodLevel() < (resting ? 20 : 15);
      if (eating > 0 || hungry && (target == null || resting || p.distanceTo(target) > 12)) {
         eat(p, true);
      }
      if (open && !flying && clock % 30 == 5 && s.energy() > 60 && !(resting && power < 0.12F) && !s.iced()) {
         FlightController.send(Action.TOGGLE_FLIGHT);
      }
      if (flying) {
         Autopilot.coast();
      }
      if (resting) {
         doing = "pulling back";
         target = p.getHealth() <= 7 ? null : target;
         if (flying) {
            if (power < 0.14F) {
               in.shiftKeyDown = target == null;
            } else {
               Autopilot.hold(in, ground(p, p.getX(), p.getZ()) + 20 - p.getY());
            }
         }
         return;
      }
      if (target != null) {
         fight(p, in, suit, s, flying);
      } else if (job) {
         toil(p, in, flying);
      } else if (!loot(p, in, flying)) {
         patrol(p, in, flying);
      }
   }

   /** News from the building site: where to be and what to look at, or that it is over. */
   public static void site(com.google.gson.JsonObject o) {
      LocalPlayer p = Minecraft.getInstance().player;
      if (p == null) {
         return;
      }
      String say = o.get("say").getAsString(), stage = o.get("stage").getAsString();
      if (stage.equals("go")) {
         if (!on) {
            begin(p);
         }
         if (!on) {
            dev.skyforge.ai.forge.ForgeClient.ask(-1, "house", "pause");
            return;
         }
         job = true;
         stand = new Vec3(o.get("x").getAsDouble() + 0.5, o.get("y").getAsDouble(), o.get("z").getAsDouble() + 0.5);
         work = new Vec3(o.get("a").getAsDouble() + 0.5, o.get("b").getAsDouble() + 0.5, o.get("c").getAsDouble() + 0.5);
         home = new Vec3(work.x, Math.min(work.y, stand.y), work.z);
         task = o.get("doing").getAsString();
      } else {
         job = false;
      }
      if (!say.isEmpty()) {
         Link.show(say);
         Link.send(stage.equals("off") ? "failed" : "arrived", say);
      }
   }

   private static void toil(LocalPlayer p, Input in, boolean flying) {
      doing = task;
      double far = Math.hypot(stand.x - p.getX(), stand.z - p.getZ());
      if (far > 5) {
         head(p, in, stand, flying, stand.y);
      } else {
         face(p, work, 9);
         if (flying) {
            Autopilot.hold(in, stand.y - p.getY());
         }
      }
      if (clock % 12 == 0) {
         p.swing(InteractionHand.MAIN_HAND);
      }
   }

   private static boolean roomAbove(LocalPlayer p) {
      return p.level().noCollision(p, p.getBoundingBox().expandTowards(0, 5, 0));
   }

   private static double ground(LocalPlayer p, double x, double z) {
      if (p.level().dimensionType().hasCeiling() || !p.level().canSeeSky(p.blockPosition())) {
         return p.getY() - 3;
      }
      return p.level().getHeight(Heightmap.Types.MOTION_BLOCKING, Mth.floor(x), Mth.floor(z));
   }

   private static boolean hostile(LocalPlayer p, LivingEntity e) {
      if (!(e instanceof Enemy) || !e.isAlive() || e.hasCustomName() || e.isInvisible() || e instanceof Warden) {
         return false;
      }
      if (e instanceof EnderMan m) {
         return m.isCreepy();
      }
      return !(e instanceof NeutralMob) || e instanceof Mob m && m.isAggressive();
   }

   private static boolean gone(LivingEntity e) {
      return Math.hypot(e.getX() - home.x, e.getZ() - home.z) > HOME + 24 || e.getY() < home.y - 22 || e.getY() > home.y + 40;
   }

   private static void look(LocalPlayer p) {
      SKIP.values().removeIf(until -> until < clock);
      LivingEntity best = p.level().getEntitiesOfClass(LivingEntity.class, p.getBoundingBox().inflate(SEE, 24, SEE), e -> hostile(p, e) && !SKIP.containsKey(e.getId())
         && !gone(e) && (p.hasLineOfSight(e) || p.level().canSeeSky(e.blockPosition().above()))).stream()
         .min(Comparator.comparingDouble(e -> p.distanceTo(e) * (p.hasLineOfSight(e) ? 1 : 2.2) - (e instanceof Creeper ? 4 : 0))).orElse(null);
      if (best != null && best != target && (target == null || p.distanceTo(best) < p.distanceTo(target) * 0.6)) {
         if (target == null) {
            blind = 0;
         }
         target = best;
      }
   }

   private static float face(LocalPlayer p, Vec3 at, float most) {
      Vec3 d = at.subtract(p.getEyePosition());
      float yaw = Mth.wrapDegrees((float)(Mth.atan2(d.z, d.x) * Mth.RAD_TO_DEG) - 90 - p.getYRot());
      float pitch = (float)-(Mth.atan2(d.y, d.horizontalDistance()) * Mth.RAD_TO_DEG) - p.getXRot();
      p.setYRot(p.getYRot() + Mth.clamp(yaw * 0.42F, -most, most));
      p.setXRot(Mth.clamp(p.getXRot() + Mth.clamp(pitch * 0.42F, -most, most), -89, 89));
      return Math.abs(yaw) + Math.abs(pitch);
   }

   private static void fight(LocalPlayer p, Input in, Suit suit, StatusPayload s, boolean flying) {
      Minecraft mc = Minecraft.getInstance();
      doing = "fighting " + target.getType().getDescription().getString();
      double far = p.distanceTo(target);
      boolean seen = p.hasLineOfSight(target), creeper = target instanceof Creeper;
      // aim where it will be, not where it was
      Vec3 lead = target.position().subtract(target.xo, target.yo, target.zo).scale(2).subtract(p.getDeltaMovement().scale(2.2));   // and allow for our own circling
      float off = face(p, target.getBoundingBox().getCenter().add(lead), 17);
      int near = p.level().getEntitiesOfClass(LivingEntity.class, target.getBoundingBox().inflate(6), e -> hostile(p, e)).size();

      blind = seen ? 0 : blind + 1;
      if (blind > 140) {
         SKIP.put(target.getId(), clock + 300);
         target = null;
         trigger(false);
         return;
      }
      if (--sideFor <= 0) {
         side = p.getRandom().nextInt(5) == 0 ? 0 : p.getRandom().nextBoolean() ? 1 : -1;
         sideFor = 24 + p.getRandom().nextInt(40);
      }
      double want = creeper ? 11 : near > 2 ? 10 : 7.5;
      if (flying) {
         Autopilot.hold(in, target.getY() + (seen ? 3.2 : 7) - p.getY());
         in.forwardImpulse = far > want + 2 || !seen ? 1 : far < want - 2 ? -1 : 0;
         in.leftImpulse = seen ? (p.horizontalCollision ? -side : side) * 0.45F : 0;
      } else {
         in.forwardImpulse = far > want + 2 || !seen ? 1 : far < want - 3 && creeper ? -1 : 0;
         in.leftImpulse = seen ? side * 0.8F : 0;
         hop(p, in);
      }

      form(p, far < 3.4 && !creeper ? near > 1 ? Gun.TWIN : p.getHealth() < 10 ? Gun.WARD : Gun.BLADE : near > 2 ? Gun.FLOAT : target.getHealth() > 30 ? Gun.CANNON : far > 16 ? Gun.BOW : Gun.PALM);
      if (far < 3.4 && seen && !creeper && p.getAttackStrengthScale(0) > 0.95F && off < 40) {
         mc.gameMode.attack(p, target);
         p.swing(InteractionHand.MAIN_HAND);
      }
      if (rocket > 0) {
         rocket--;
      }
      if (suit.missiles > 0 && s.missiles() >= 4 && rocket == 0 && seen && far > 7 && off < 8 && (near > 2 || target.getHealth() > 30)) {
         FlightController.send(Action.LOCK);
         FlightController.send(Action.MISSILE);
         rocket = 90;
      } else if (seen && s.targetId() == -1 && off < 6 && clock % 25 == 0) {
         FlightController.send(Action.LOCK);
      }
      if (pause > 0) {
         pause--;
      }
      held++;
      boolean beam = suit.weapons.get(s.weapon() % suit.weapons.size()) == Weapon.BEAM || Guns.of(p).steady(), blade = Guns.blade(p);
      if (firing) {
         boolean lost = !seen || off > 45 || blade, done = beam ? held > 34 : held > 9 + (far > 14 || target.getHealth() > 18 ? 12 : 0) && (off < 9 || held > 30);
         if (lost || done || s.overheated()) {
            trigger(false);
            pause = beam ? 5 : 7;
         }
      } else if (!blade && pause == 0 && seen && off < 22 && far < 42 && !s.overheated() && s.heat() < 82 && eating == 0) {
         trigger(true);
      }
   }

   private static void form(LocalPlayer p, Gun want) {
      if (shape > 0) {
         shape--;
      } else if (SuitHelper.active(p) != null && SuitHelper.active(p).nano() && Guns.of(p) != want && dev.skyforge.ai.forge.ForgeClient.ready()) {
         dev.skyforge.ai.forge.ForgeClient.ask(-1, "style", "gun:" + want.ordinal());
         shape = 70;                              // long enough to unfold and be of use
      }
   }

   private static void hop(LocalPlayer p, Input in) {
      if (jump > 0) {
         jump--;
      } else if (p.onGround() && p.horizontalCollision) {
         in.jumping = true;
         jump = 14;                                // further apart than a double tap
      }
   }

   private static void head(LocalPlayer p, Input in, Vec3 to, boolean flying, double high) {
      float off = Math.abs(Mth.wrapDegrees((float)(Mth.atan2(to.z - p.getZ(), to.x - p.getX()) * Mth.RAD_TO_DEG) - 90 - p.getYRot()));
      face(p, new Vec3(to.x, flying ? p.getEyeY() - 1.2 : p.getEyeY() - 0.4, to.z), 9);
      double far = Math.hypot(to.x - p.getX(), to.z - p.getZ()), speed = p.getDeltaMovement().horizontalDistance();
      if (off < 50 && !(flying && far < speed * 7)) {
         in.forwardImpulse = 1;
         in.up = true;
      }
      if (flying) {
         Autopilot.hold(in, p.horizontalCollision ? 9 : high - p.getY());
      } else {
         hop(p, in);
      }
   }

   private static boolean loot(LocalPlayer p, Input in, boolean flying) {
      if (prize == null || !prize.isAlive()) {
         prize = clock % 10 != 0 || p.getInventory().getFreeSlot() < 0 ? null : p.level().getEntitiesOfClass(ItemEntity.class, p.getBoundingBox().inflate(16), i -> !SKIP.containsKey(i.getId())
            && !i.isInLava() && i.position().distanceTo(home) < HOME + 20).stream().min(Comparator.comparingDouble(p::distanceToSqr)).orElse(null);
         chase = 0;
      }
      if (prize == null) {
         return false;
      }
      if (++chase > 130) {
         SKIP.put(prize.getId(), clock + 1200);
         prize = null;
         return false;
      }
      doing = "picking up " + prize.getItem().getHoverName().getString();
      double flat = Math.hypot(prize.getX() - p.getX(), prize.getZ() - p.getZ());
      head(p, in, prize.position(), flying, flat < 3 ? prize.getY() - 1.5 : prize.getY() + 3);
      return true;
   }

   private static void patrol(LocalPlayer p, Input in, boolean flying) {
      doing = "on patrol";
      if (spot == null || Math.hypot(spot.x - p.getX(), spot.z - p.getZ()) < 4 || ++chase > 300) {
         double a = p.getRandom().nextDouble() * Math.PI * 2, r = 12 + p.getRandom().nextDouble() * (HOME - 14);
         spot = new Vec3(home.x + Math.cos(a) * r, 0, home.z + Math.sin(a) * r);
         chase = 0;
      }
      double top = Math.max(ground(p, p.getX(), p.getZ()), ground(p, Mth.lerp(Math.min(1, 9 / Math.max(1, p.position().distanceTo(spot))), p.getX(), spot.x),
         Mth.lerp(Math.min(1, 9 / Math.max(1, p.position().distanceTo(spot))), p.getZ(), spot.z)));
      head(p, in, spot, flying, top + 7);
   }

   /** Food from the hotbar, then back to what was in the hand. */
   private static void eat(LocalPlayer p, boolean go) {
      var use = Minecraft.getInstance().options.keyUse;
      if (!go || eating > 0 && --eating == 0 || eating > 0 && !p.getInventory().getSelected().has(DataComponents.FOOD)) {
         if (slot >= 0) {
            use.setDown(false);
            p.getInventory().selected = slot;
            slot = -1;
         }
         eating = 0;
         return;
      }
      if (eating > 0) {
         use.setDown(true);
         return;
      }
      for (int i = 0; i < 9; i++) {
         var food = p.getInventory().getItem(i).get(DataComponents.FOOD);
         if (food != null && food.effects().isEmpty()) {     // nothing that could poison
            trigger(false);
            slot = p.getInventory().selected;
            p.getInventory().selected = i;
            eating = 42;
            return;
         }
      }
   }
}
