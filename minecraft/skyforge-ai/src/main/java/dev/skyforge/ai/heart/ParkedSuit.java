package dev.skyforge.ai.heart;

import dev.skyforge.suit.Suit;
import dev.skyforge.suit.SuitHelper;
import java.util.UUID;
import net.minecraft.core.Rotations;
import net.minecraft.nbt.CompoundTag;
import net.minecraft.network.chat.Component;
import net.minecraft.network.syncher.EntityDataAccessor;
import net.minecraft.network.syncher.EntityDataSerializers;
import net.minecraft.network.syncher.SynchedEntityData;
import net.minecraft.server.level.ServerPlayer;
import net.minecraft.tags.DamageTypeTags;
import net.minecraft.util.Mth;
import net.minecraft.world.InteractionHand;
import net.minecraft.world.InteractionResult;
import net.minecraft.world.damagesource.DamageSource;
import net.minecraft.world.entity.EntityType;
import net.minecraft.world.entity.EquipmentSlot;
import net.minecraft.world.entity.decoration.ArmorStand;
import net.minecraft.world.entity.player.Player;
import net.minecraft.world.item.ItemStack;
import net.minecraft.world.level.Level;
import net.minecraft.world.phys.Vec3;

/** A suit left standing where its pilot stepped out. It holds the real pieces, so nothing is copied. */
public class ParkedSuit extends ArmorStand {
   public static final int OPEN = 1, FLYING = 2, HOVER = 4, AIM = 8;
   private static final EntityDataAccessor<Byte> STATE = SynchedEntityData.defineId(ParkedSuit.class, EntityDataSerializers.BYTE);
   private UUID owner;
   /** Being boarded, left or flown. Not saved: after a restart it simply stands. */
   boolean busy;
   /** Where it goes back to by itself, or null while it is where it belongs. Saved. */
   Party.Home home;
   /** Already worn: for a blink this is only its picture, so the suit never flickers. Never saved, never dropped. */
   int ghost;
   // how far the plates are apart and how much it is flying, for the picture
   private float open, openOld, air, airOld, tilt, tiltOld, aim, aimOld, spin, spinOld;
   private boolean turning;

   public ParkedSuit(EntityType<? extends ParkedSuit> type, Level level) {
      super(type, level);
   }

   static ParkedSuit make(ServerPlayer p, Vec3 at, float yaw) {
      return stand(p.level(), p.getUUID(), at, yaw);
   }

   /** Another stand for the same owner, still empty. */
   static ParkedSuit copy(ParkedSuit from, Level level, Vec3 at, float yaw) {
      return stand(level, from.owner, at, yaw);
   }

   private static ParkedSuit stand(Level level, UUID owner, Vec3 at, float yaw) {
      ParkedSuit s = new ParkedSuit(dev.skyforge.ai.gear.Gear.PARKED.get(), level);
      s.owner = owner;
      s.moveTo(at.x, at.y, at.z, yaw, 0);
      s.face(yaw);
      s.yBodyRotO = s.yHeadRotO = yaw;
      return s;
   }

   void face(float yaw) {
      setYRot(yaw);
      setYBodyRot(yaw);
      setYHeadRot(yaw);
   }

   public UUID owner() {
      return owner;
   }

   public Suit suit() {
      for (EquipmentSlot slot : SuitHelper.ARMOR) {
         Suit s = SuitHelper.worn(this, slot);
         if (s != null) {
            return s;
         }
      }
      return null;
   }

   @Override
   protected void defineSynchedData(SynchedEntityData.Builder b) {
      super.defineSynchedData(b);
      b.define(STATE, (byte)0);
   }

   void state(int bits) {
      entityData.set(STATE, (byte)bits);
   }

   private boolean has(int bit) {
      return (entityData.get(STATE) & bit) != 0;
   }

   /** Hands it back to the world as it is. */
   void rest() {
      busy = false;
      noPhysics = false;
      setNoGravity(false);
      state(0);
   }

   @Override
   public void tick() {
      super.tick();
      if (level().isClientSide) {
         openOld = open;
         airOld = air;
         open = Mth.clamp(open + (has(OPEN) ? 0.14F : -0.12F), 0, 1);
         air = Mth.clamp(air + (has(FLYING) || has(HOVER) ? 0.16F : -0.14F), 0, 1);
         tiltOld = tilt;
         tilt = Mth.clamp(tilt + (has(FLYING) ? 0.12F : -0.12F), 0, 1);
         aimOld = aim;
         aim = Mth.clamp(aim + (has(AIM) ? 0.3F : -0.18F), 0, 1);
         if (tickCount % 10 == 1) {
            var under = level().getBlockState(blockPosition());
            turning = under.getBlock() instanceof SuitStand && under.getValue(SuitStand.TURN);
         }
         spinOld = spin;
         spin = turning && !has(FLYING) && !has(HOVER) ? spin + 1.2F : Mth.rotLerp(0.15F, spin, 0);
         if (Math.abs(spin) > 360) {
            spin -= 360;
            spinOld -= 360;
         }
      } else {
         if (ghost > 0) {
            if (--ghost == 0) {
               discard();
            }
         } else if (suit() == null && !busy) {
            Calls.forget(this);
            discard();
         } else if (getY() < level().getMinBuildHeight() - 8) {      // it doesn't fall out of the world: it waits to be called
            setPos(getX(), level().getMinBuildHeight() - 6, getZ());
            setDeltaMovement(Vec3.ZERO);
            setNoGravity(true);
         } else if (!busy && home != null) {
            Party.home(this, 0);
         } else if (!busy && tickCount % 40 == 1) {
            Calls.remember(this);
         }
      }
   }

   public float open(float partial) {
      float k = Mth.lerp(partial, openOld, open);
      return k * k * (3 - 2 * k);
   }

   public float air(float partial) {
      float k = Mth.lerp(partial, airOld, air);
      return k * k * (3 - 2 * k);
   }

   /** How far it lies forward in flight; upright when it hovers. */
   public float tilt(float partial) {
      float k = Mth.lerp(partial, tiltOld, tilt);
      return k * k * (3 - 2 * k);
   }

   public float aim(float partial) {
      return Mth.lerp(partial, aimOld, aim);
   }

   public float spin(float partial) {
      return Mth.lerp(partial, spinOld, spin);
   }

   @Override
   public InteractionResult interactAt(Player who, Vec3 at, InteractionHand hand) {
      if (busy || hand != InteractionHand.MAIN_HAND) {
         return InteractionResult.PASS;
      }
      if (who instanceof ServerPlayer p) {
         if (owner != null && !owner.equals(p.getUUID())) {
            p.displayClientMessage(Component.literal("This suit answers to someone else"), true);
         } else if (p.isShiftKeyDown()) {
            for (EquipmentSlot slot : SuitHelper.ARMOR) {
               ItemStack piece = getItemBySlot(slot);
               setItemSlot(slot, ItemStack.EMPTY);
               if (!piece.isEmpty() && !p.getInventory().add(piece)) {
                  p.drop(piece, false);
               }
            }
            Calls.forget(this);
            discard();
         } else if (p.getItemInHand(hand).getItem() instanceof dev.skyforge.suit.SuitArmorItem piece && piece.suit == suit() && getItemBySlot(piece.getEquipmentSlot()).isEmpty()) {
            setItemSlot(piece.getEquipmentSlot(), p.getItemInHand(hand).copyWithCount(1));      // a piece that was still missing
            p.getItemInHand(hand).shrink(1);
            dev.skyforge.power.PowerSystem.sound(p, dev.skyforge.registry.ModContent.SERVO.get(), 0.9F, 1);
         } else {
            Calls.board(p, this);
         }
      }
      return InteractionResult.sidedSuccess(level().isClientSide);
   }

   @Override
   public boolean shouldBeSaved() {
      return ghost == 0 && super.shouldBeSaved();
   }

   @Override
   public void kill() {
      if (ghost > 0) {
         discard();
      } else {
         super.kill();
      }
   }

   @Override
   public boolean hurt(DamageSource source, float amount) {
      return false;
   }

   @Override
   public boolean isInvulnerableTo(DamageSource source) {
      return !source.is(DamageTypeTags.BYPASSES_INVULNERABILITY);
   }

   @Override
   public boolean isPickable() {
      return !has(OPEN) && !has(FLYING) && super.isPickable();
   }

   @Override
   public Component getName() {
      Suit s = suit();
      return s == null ? super.getName() : Component.literal(s.displayName);
   }

   private float hover() {
      return air(1) * (1 - tilt(1));
   }

   private float limb(float rest, float wide) {
      return rest + (wide - rest) * open(1);
   }

   @Override
   public Rotations getHeadPose() {
      return new Rotations(level().isClientSide ? Mth.lerp(aim(1), 9 * (1 - open(1)) * (1 - air(1)) - 60 * tilt(1), getXRot()) : 0, 0, 0);
   }

   @Override
   public Rotations getRightArmPose() {
      float a = aim(1);
      return new Rotations(a * (getXRot() - 90), 0, (1 - a) * (limb(4 + Mth.sin(tickCount * 0.05F), 24) + hover() * 9));
   }

   @Override
   public Rotations getLeftArmPose() {
      return new Rotations(0, 0, -limb(4 + Mth.sin(tickCount * 0.05F), 24) - hover() * 9);
   }

   @Override
   public Rotations getRightLegPose() {
      return new Rotations(hover() * (7 + 3 * Mth.sin(tickCount * 0.09F)), 0, 0);
   }

   @Override
   public Rotations getLeftLegPose() {
      return new Rotations(hover() * (2 + 3 * Mth.sin(tickCount * 0.09F + 1)), 0, 0);
   }

   @Override
   public void addAdditionalSaveData(CompoundTag tag) {
      super.addAdditionalSaveData(tag);
      if (owner != null) {
         tag.putUUID("Pilot", owner);
      }
      if (home != null) {
         tag.put("Home", home.save());
      }
   }

   @Override
   public void readAdditionalSaveData(CompoundTag tag) {
      super.readAdditionalSaveData(tag);
      owner = tag.hasUUID("Pilot") ? tag.getUUID("Pilot") : null;
      home = tag.contains("Home") ? Party.Home.load(tag.getCompound("Home")) : null;
      setNoGravity(false);
   }
}
